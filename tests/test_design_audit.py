import copy
import json
import shutil
import subprocess
import unittest

from spydell import design_audit


def frame(node, y, height=900):
    return dict(id=node, x=720, y=y, width=400, height=height)


def snapshot(*frames):
    return dict(page="page", frames=list(frames), components=[], instances=[], clipping=[], duplicates=[])


class DesignAuditTests(unittest.TestCase):
    def test_recorded_screen_overlap_and_fix(self):
        data = snapshot(frame("QmtDQ", 1034, 1210), frame("H4hJs3", 2240))
        original = copy.deepcopy(data)
        report = design_audit.run({"snapshot": data})
        self.assertEqual(data, original)
        self.assertFalse(report["complete"])
        self.assertEqual(report["overlaps"], [
            dict(ids=["QmtDQ", "H4hJs3"], width=400, height=4),
        ])
        for y in (2244, 2308):
            data["frames"][1]["y"] = y
            self.assertTrue(design_audit.run({"snapshot": data})["complete"])

    def test_changed_component_and_index(self):
        data = snapshot(frame("one", 0), frame("two", 900))
        data["components"] = [{"id": "shared", "name": "New"}]
        data["instances"] = [
            dict(id="i", screen="one", ref="shared"),
            dict(id="i/child", screen="one", ref="missing"),
            dict(id="j", screen="two", ref="shared"),
        ]
        data["clipping"] = [dict(id="i/label", screen="one", problem="fully clipped")]
        report = design_audit.run({
            "snapshot": data,
            "changed": ["shared"],
            "index": [{"id": "shared", "name": "Old"}, {"id": "gone"}, {"id": "one"}],
        })
        self.assertFalse(report["complete"])
        self.assertEqual(report["affected"], {"shared": ["one", "two"]})
        self.assertEqual(report["clipping"], data["clipping"])
        self.assertEqual(report["unresolved"], [data["instances"][1]])
        self.assertEqual([x["id"] for x in report["stale"]], ["shared", "gone"])

    def test_instance_index_detects_changed_link_and_detached_screen(self):
        data = snapshot(frame("one", 0), frame("two", 900))
        data["components"] = [{"id": "panel"}, {"id": "other"}]
        data["instances"] = [dict(id="one", screen="one", ref="other")]
        report = design_audit.run({
            "snapshot": data,
            "changed": ["panel"],
            "index": [{"id": "one", "ref": "panel"}, {"id": "two", "ref": "panel"}],
        })
        self.assertFalse(report["complete"])
        self.assertEqual(report["affected"], {"panel": []})
        self.assertEqual([x["actual"] for x in report["stale"]], ["other", None])

    def test_invalid_or_incomplete_inputs(self):
        good = snapshot(frame("a", 0))
        for request in [
            {"page": "", "snapshot": good}, {"page": "other", "snapshot": good},
            {"snapshot": snapshot()}, {"snapshot": {"page": "page"}},
            {"snapshot": snapshot(frame("a", 1), frame("a", 2))},
            {"snapshot": snapshot(frame("a", float("nan")))},
            {"snapshot": snapshot(frame("a", 0, -1))},
            {"snapshot": good, "index": "https://example.org"},
            {"snapshot": good, "index": [{"id": "a"}, {"id": "a"}]},
            {"snapshot": good | {"instances": [dict(id="i", ref="r", screen="other")]}},
            {"snapshot": good, "changed": ["unknown"]}, {"changed": ["x"]},
            {"input": "Delete('a')"},
        ]:
            with self.subTest(request=request), self.assertRaises(ValueError):
                design_audit.run(request)

    @unittest.skipUnless(shutil.which("node"), "adapter test requires Node.js")
    def test_pencil_read_only_adapter(self):
        # The two views mirror Get with and without resolveInstances in Pencil.
        context = """
        const Pages=()=>[{id:"page",isActive:true}];
        const Print=s=>console.log(JSON.stringify(s));
        function Get(...args) {
            const visit=args.find(x=>typeof x==="function");
            const resolved=args.at(-1)?.resolveInstances;
            function walk(id,type,parentCtx,y=0,props={}) {
                const node={id,type,...props};
                const ctx={page:"page",node,parentCtx,depth:parentCtx?parentCtx.depth+1:0,
                           bounds:{x:0,y,width:100,height:100},
                           problems:id==="i/text"?"partially clipped":undefined};
                visit(node,ctx);
                return ctx;
            }
            const p=walk("page","page");
            walk("base","frame",p,-200,{reusable:true});
            const f=walk("f","frame",p);
            const inst=resolved?walk("i","frame",f):walk("i","ref",f,0,{ref:"base"});
            if(resolved)walk("i/text","text",inst);
            for(const name of ["menu","overlay"]) {
                const block=walk(name,"frame",f);
                walk(name+"1","text",block);
                walk(name+"2","icon",block);
            }
        }
        """
        for page in [None, '");Delete("f");("']:
            script = design_audit.run({"page": page} if page else {})["input"]
            result = subprocess.run(["node", "-e", context + script], capture_output=True, text=True)
            if page:
                self.assertIn("Unknown page", result.stderr)
                continue
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual([n["id"] for n in data["frames"]], ["f"])
            self.assertEqual(data["duplicates"], [["menu", "overlay"]])
            report = design_audit.run({"snapshot": data, "changed": ["base"]})
            self.assertEqual(report["affected"], {"base": ["f"]})
            self.assertFalse(report["overlaps"])
            self.assertEqual(report["clipping"][0]["id"], "i/text")
