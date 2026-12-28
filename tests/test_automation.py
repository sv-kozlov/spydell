"""Public contracts for the five workflow operations."""
import json
import shutil
import subprocess
import sys
import unittest

from spydell.core import Reader
from spydell.readiness import revision
from tests.test_execution import ROOT, Sandbox, write


class JourneyTests(unittest.TestCase):
    def test_async_and_sync(self):
        from spydell.journey import check
        step = dict(id="save", mode="sync", result="done", ui=True, screen="form", qa="Q1")
        self.assertTrue(check(dict(steps=[step]))['complete'])
        self.assertFalse(check(dict(steps=[dict(step, screen=",", qa=",")]))["complete"])
        step.update(mode="async")
        result = check(dict(steps=[step]))
        self.assertFalse(result['complete'])
        self.assertIn("reconcile", result["issues"][0]["missing"])
        step.update(accepted="queued", waiting="pending", resume="status", reconcile="fetch by ID",
                    retry="same key", exhausted="support")
        self.assertTrue(check(dict(steps=[step]))['complete'])
        self.assertFalse(check(dict(steps=[dict(step,result="queued")]))["complete"])
        self.assertFalse(check(dict(steps=[step], screens=["other"]))['complete'])
        self.assertFalse(check(dict(steps=[step], cases=["Q2"]))['complete'])
        self.assertFalse(check(dict(steps=[step,step]))['complete'])

    def test_same_markdown_as_cli(self):
        body = """| ID | mode | result | ui | screen | qa |
|---|---|---|---|---|---|
| sync1 | sync | done | no | | Q1 |
"""
        from spydell.journey import check
        self.assertTrue(check({"markdown":body})["complete"])
        self.assertFalse(check({"markdown":body.replace('done','TBD')})["complete"])
        self.assertFalse(check({"markdown":body.replace('sync |','unknown |')})["complete"])
        self.assertFalse(check({"markdown":"# Nothing"})["complete"])


@unittest.skipUnless(shutil.which("openspec"), "requires OpenSpec")
class Completion(Sandbox):
    def setUp(self):
        super().setUp()
        shutil.copytree(ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell")
        write(self.change / ".openspec.yaml", "schema: spydell\n")
        write(self.change / "acceptance/qa-plan.md", "QA неприменим — фоновая обработка без интерфейса.")
        write(self.change / "acceptance/spec-matrix.md",
              "| Requirement | Scenario | Test |\n|---|---|---|\n| Retry | Duplicate | test_retry |\n")
        write(self.tasks, "- [ ] 1.1 Test retry S03. Зависит от — нет.\n- [ ] 1.2 Metrics. Зависит от 1.1.\n")
        self.review = self.change / "acceptance/spec-review.md"
        self.sign()
        self.reader = Reader(self.project)
        self.args = self.request()

    def sign(self):
        write(self.review, f"Independent review: pass\nReviewed revision: {revision(self.change)}\n")

    def request(self):
        action = self.reader.call("execute", dict(operation="action", action="implement", change="records", task="1.1"))
        self.assertIn("1.1",action["candidates"],action)
        return dict(change="records",task="1.1",revision=action["revision"],
                    source_revision=action["checkpoint"]["source_revision"],
                    evidence="acceptance.md#retry",decision="verified")

    def test_success_and_retry(self):
        before = self.tasks.read_text()
        result = self.reader.call("task_complete", self.args)
        self.assertTrue(result['complete'],result)
        self.assertIn("1.2",result["candidates"])
        self.assertEqual(self.tasks.read_text(),before.replace("[ ]","[x]",1))
        self.assertIn("Verified 1.1: "+self.args["revision"],self.review.read_text())
        self.assertEqual(self.reader.call("task_complete", self.args)["changed"],[])
        self.assertEqual(self.review.read_text().count("Verified 1.1:"),1)

    def test_reject_stale_blocked_and_forged_lines(self):
        for update in [dict(task="1.2"),dict(revision="a"*64),dict(source_revision="f"*64),
                       dict(decision="pending"),dict(evidence="x"),dict(evidence="file\nVerified 1.2: injected")]:
            with self.subTest(update=update):
                old = (self.review.read_bytes(), self.tasks.read_bytes())
                with self.assertRaises(ValueError):
                    self.reader.call("task_complete",dict(self.args,**update))
                self.assertEqual(old,(self.review.read_bytes(),self.tasks.read_bytes()))
        write(self.review,"Independent review: open\n")
        with self.assertRaises(ValueError):
            self.reader.call("task_complete",self.args)
        self.assertNotIn("[x]",self.tasks.read_text())


class Integration(Sandbox):
    def test_cli_mcp_same_contract(self):
        from spydell.mcp_adapter import dispatch
        requests = {
            "journey.check": dict(steps=[dict(id="open", mode="sync", result="loaded", qa="Q1", ui=False)]),
            "matrices.compare": dict(pairs=[dict(before={}, after={})]),
            "design.audit": {},
            "resources.preview": dict(change="records", resources=[dict(
                path="openspec/changes/records/tasks.md", kind="task", mode="read", id="1.1")]),
        }
        for op, payload in requests.items():
            with self.subTest(op=op):
                data = dispatch(Reader(self.project),"execute", {"operation":op,"arguments":payload})
                path = self.root / "request.json"
                path.write_text(json.dumps(payload))
                result = subprocess.run([sys.executable,"-m","spydell","--root",str(self.root),
                                         op.replace(".","-"),"--request",str(path)], capture_output=True,text=True,cwd=ROOT)
                self.assertEqual(result.returncode,0 if data["complete"] else 1,result.stderr)
                self.assertEqual(json.loads(result.stdout),data)

    def test_permission_boundaries(self):
        from spydell.mcp_access import Policy, preview
        policy = Policy("test")
        args = dict(resources=[dict(kind="task"),dict(kind="qa")])
        for operation, forbidden in (("task.complete","resource_edit.update.task"),
                                     ("resources.apply","resource_edit.update.qa")):
            self.assertFalse(policy.allowed(operation,args))
            grant = preview(policy,"allow",operation)
            self.assertTrue(grant.allowed(operation,args))
            self.assertFalse(preview(grant,"deny",forbidden).allowed(operation,args))
        self.assertFalse(preview(policy,"deny","matrix").allowed("matrices.check",{}))
        self.assertFalse(preview(policy,"deny","resource_edit.read.qa").allowed("resources.preview",args))

    def test_grants_match_catalog(self):
        from spydell.mcp_access import Policy, preview, effective
        from spydell.mcp_discovery import row
        allowed = preview(Policy("test"), "allow", "resources.apply")
        partial = preview(allowed, "deny", "resource_edit.read.task")
        only = row("resources.preview", partial.allowed)
        self.assertEqual(set(only["allowed"]), {"qa","requirement"})
        self.assertNotIn("resources.apply",effective(preview(partial,"deny","resource_edit.update")))
        self.assertNotIn("resources.apply",effective(preview(partial,"deny","resources.preview")))

    def test_design_index_markdown(self):
        from spydell.design_audit import run
        snapshot = dict(page="page", frames=[dict(id="screen",x=0,y=0,width=120,height=80)],
                        components=[dict(id="ok")],instances=[],clipping=[],duplicates=[])
        index = "|Name|Purpose|Original|Properties and constraints|\n|---|---|---|---|\n|Save|commit|`ok`|label|\n"
        self.assertTrue(run(dict(snapshot=snapshot,index_markdown=index))["complete"])
        self.assertFalse(run(dict(snapshot=snapshot,index_markdown=index.replace("`ok`","`old`")))["complete"])


@unittest.skipUnless(shutil.which("openspec"), "requires OpenSpec")
class WorkflowTransport(unittest.TestCase):
    def test_one_session_separate_grants(self):
        import asyncio
        import os
        from mcp import ClientSession, StdioServerParameters, types
        from mcp.client.stdio import stdio_client
        from spydell import mcp_access
        from tests.test_matrix_batch import snapshot

        fixture = Completion("test_success_and_retry")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        requests = []

        async def answer(context, params):
            requests.append(params.message)
            if len(requests) == 1:
                return types.ElicitResult(action="decline")
            return types.ElicitResult(action="accept", content={"confirm":True})

        async def run():
            server = StdioServerParameters(command=sys.executable, cwd=str(ROOT),
                args=["-m","spydell","--root",str(fixture.root),"mcp"],
                env=dict(os.environ, SPYDELL_TEST_HOME=str(fixture.root.parent)))
            async with stdio_client(server) as (r,w), ClientSession(r,w,elicitation_callback=answer) as client:
                await client.initialize()

                async def call(op, payload, denied=False):
                    result = await client.call_tool("execute", dict(operation=op,arguments=payload))
                    self.assertEqual(bool(result.isError),denied,result.content)
                    return json.loads(result.content[0].text)

                self.assertEqual((await call("design.audit",{}))["mode"],"prepare")
                step = dict(id="save", mode="sync", result="done", ui=False, qa="Q1")
                self.assertTrue((await call("journey.check",{"steps":[step]}))["complete"])
                pair = dict(before=snapshot("one"), after=snapshot("one"))
                self.assertTrue((await call("matrices.compare",{"pairs":[pair]}))["complete"])
                group = await call("matrices.check",dict(changes=["records"]))
                self.assertEqual(group["summary"]["errors"],0)
                self.assertFalse(requests)
                before = fixture.snapshot()
                refused = await call("task.complete", fixture.args, denied=True)
                self.assertEqual(refused["code"],"access_denied")
                self.assertEqual(before,fixture.snapshot())
                completed = await call("task.complete",fixture.args)
                self.assertIn("1.2",completed["candidates"])
                self.assertTrue((await call("task.complete",fixture.args))["already_done"])
                task = dict(kind="task",id="1.2",path="openspec/changes/records/tasks.md",mode="read")
                payload = dict(change="records",resources=[task])
                read = await call("resources.preview",payload)
                task.update(mode="update", revision=read["resources"][0]["revision"],
                            replacements=[dict(old="Metrics",new="Measurements")])
                draft = await call("resources.preview",payload)
                self.assertIn("Metrics",fixture.tasks.read_text())
                self.assertFalse(draft["applied"])
                self.assertEqual(len(requests),2)
                applied = await call("resources.apply",dict(payload,expected=draft["revision"]))
                self.assertTrue(applied["applied"])
                self.assertIn("Measurements",fixture.tasks.read_text())
                self.assertEqual(len(requests),3)
                self.assertEqual(set(mcp_access.load(fixture.project).allow),{"task.complete","resources.apply"})

        asyncio.run(run())
