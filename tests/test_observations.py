import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from spydell import assignments
from spydell.codex import Harness, _turn_text
from spydell.observations import ObservationCheck


class Observations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "facts.json"
        self.file.write_text('{"start":true,"stop":false,"keep":0,"device":null,"extra":"private"}')
        self.spec = dict(source="facts.json", expected=dict(start=True, stop=True, keep=False,
                                                           device="usb", access=True))
        self.verdicts = dict(start="match", stop="mismatch", keep="mismatch",
                             device="unknown", access="unknown")

    def check(self):
        return ObservationCheck(self.root, self.spec)

    def test_stable_observation_prefix(self):
        for name in ("b.md", "a.md"):
            (self.root / name).write_text("text " + name)
        first = ObservationCheck(self.root, self.spec | dict(required_sources=["b.md", "a.md"]))
        second = ObservationCheck(self.root, self.spec | dict(
            required_sources=["a.md", "b.md"], expected={"new_condition": 42}))
        payload = dict(version="receipt-1", revision="plan-1", assignment={"action": "verify"},
                       user_goal="goal", constraints="limits", authorized=False)
        a = _turn_text(payload, "prompt 1", first)
        b = _turn_text(payload | dict(version="receipt-2", revision="plan-2"), "prompt 2", second)
        self.assertEqual(a.split('"conditions":')[0], b.split('"conditions":')[0])
        self.assertLess(a.index("text a.md"), a.index("text b.md"))
        self.assertLess(a.index("text b.md"), a.index("prompt 1"))
        self.assertNotIn("receipt-1", a)
        self.assertEqual(payload["version"], "receipt-1")
        for field in ("goal", "limits", "plan-1", '"authorized":false'):
            self.assertIn(field, a)

    def test_observation_source(self):
        (self.root / "link.json").symlink_to(self.file)
        for source in ("../facts.json", str(self.file), "link.json", "absent.json", None):
            with self.assertRaises(ValueError):
                ObservationCheck(self.root, self.spec | dict(source=source))
        for expected in ({}, {"a": None}, {"a": []}, {"": True}, {"a": float("inf")}):
            with self.assertRaises(ValueError):
                ObservationCheck(self.root, self.spec | dict(expected=expected))
        for content in ('{"start":1,"start":2}', '[]', '{"start":1e999}', '{"start":{}}'):
            self.file.write_text(content)
            with self.assertRaises(ValueError):
                self.check()

    def test_observation_verdicts(self):
        check = self.check()
        self.assertNotIn("private", check.instruction())
        good = dict(work="План 1.1 → 1.2", verdicts=self.verdicts)
        result = check.evaluate(json.dumps(good))
        self.assertEqual(result["observation_check"]["status"], "passed")
        self.assertEqual(result["observation_check"]["counts"], dict(match=1, mismatch=2, unknown=2))
        self.assertNotIn("План", result["answer"])
        self.assertEqual(result["agent_note"], good["work"])
        for verdicts in (self.verdicts | dict(start="mismatch"), self.verdicts | dict(device="match"),
                         self.verdicts | dict(start="mismatch", stop="match"),
                         self.verdicts | dict(other="match"), {}, [], None):
            result = check.evaluate(json.dumps(good | dict(verdicts=verdicts)))
            self.assertEqual(result["observation_check"]["status"], "failed")
        for raw in ('расхождения во всех трёх сценариях', '{"verdicts":{},"verdicts":{}}',
                    json.dumps(good | dict(mismatch_count=3))):
            self.assertEqual(check.evaluate(raw)["observation_check"]["status"], "failed")

    def test_observation_drift(self):
        check = self.check()
        raw = json.dumps(dict(work="OK", verdicts=self.verdicts))
        self.file.write_text('{}')
        for _ in range(2):
            result = check.evaluate(raw)
            self.assertEqual(result["observation_check"]["issues"], ["source_changed"])
            self.assertFalse(result["answer"])
            self.file.unlink(missing_ok=True)

    def test_observation_turn(self):
        rpc, reader = Mock(), Mock()
        reader.project.root = self.root
        reader.call.return_value = dict(complete=True, version="v1", mode="full",
            assignment=assignments.prepare("plan", ["user"], "Task", [], True))
        client = Harness(rpc, "thread")
        opts = dict(operation="handoff", change="demo", task="1.1", action="plan", goal="Plan")
        with self.assertRaises(ValueError):
            client.turn(reader, opts | dict(observation_check={}))
        rpc.request.assert_not_called()
        rpc.request.side_effect = [{}, {"turn": {"id": "t"}}]
        raw = json.dumps(dict(work="Plan", verdicts=self.verdicts | dict(start="mismatch")))
        def item(body):
            return dict(method="item/completed", params=dict(threadId="thread", turnId="t",
                        item=dict(type="agentMessage", text=body)))
        rpc.event.side_effect = [item("checking"), item(raw), dict(method="turn/completed",
            params=dict(threadId="thread", turn=dict(id="t", status="completed")))]
        result = client.turn(reader, opts | dict(observation_check=self.spec))
        self.assertNotIn("outputSchema", rpc.request.call_args.args[1])
        self.assertIn("только JSON", rpc.request.call_args.args[1]["input"][0]["text"])
        self.assertTrue(result["delivery_ok"])
        self.assertEqual(result["observation_check"]["disputed"], ["start"])
        self.assertEqual(result["observation_check"]["status"], "failed")
        self.assertEqual(result["observation_check"]["counts"]["mismatch"], 2)

    def test_observation_materials(self):
        doc = self.root / "design.md"
        doc.write_text("Known specification")
        (self.root / "alias.md").symlink_to(doc)
        for paths in ("design.md", ["alias.md"], ["design.md"] * 2, ["../design.md"],
                      ["absent.md"], [".git/config.txt"], ["facts.json"], [None]):
            with self.assertRaises(ValueError):
                ObservationCheck(self.root, self.spec | dict(required_sources=paths))
        check = ObservationCheck(self.root, self.spec | dict(required_sources=["design.md"]))
        self.assertIn("Known specification", check.instruction())
        doc.write_text("Changed specification")
        report = check.evaluate(json.dumps(dict(work="OK", verdicts=self.verdicts)))
        self.assertEqual(report["observation_check"]["issues"], ["source_changed"])
        self.assertFalse(report["answer"])

    def test_observation_reuse(self):
        doc = self.root / "design.md"
        doc.write_text("First version")
        spec = self.spec | dict(required_sources=["design.md"])
        rpc, reader = Mock(), Mock()
        reader.project.root = self.root
        reader.call.return_value = dict(complete=True, version="v1", mode="full",
            assignment=assignments.prepare("plan", ["user"], "Task", [], True))
        client = Harness(rpc, "thread")
        raw = json.dumps(dict(work="Plan", verdicts=self.verdicts))
        client._finish = Mock(side_effect=lambda *a, **kw: dict(answer=raw, compacted=False, rereads=[]))
        rpc.request.return_value = dict(turn=dict(id="t"))
        def run():
            result = client.turn(reader, dict(operation="context", change="demo", task="1.1",
                                 action="plan", goal="Plan", observation_check=spec))
            return result["observation_check"]["sources"], rpc.request.call_args.args[1]["input"][0]["text"]
        receipt, first = run()
        self.assertIn("First version", first)
        reused, second = run()
        self.assertNotIn("First version", second)
        self.assertEqual(receipt["sent"], reused["reused"])
        doc.write_text("Second version")
        self.assertIn("Second version", run()[1])
        client.compacted(dict(method="thread/compacted", params=dict(threadId="thread")))
        self.assertIn("Second version", run()[1])
