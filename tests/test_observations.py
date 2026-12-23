import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from io import StringIO
from contextlib import redirect_stdout

from spydell import assignments
from spydell.codex import Harness, _turn_text, run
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

    def named(self):
        self.file.write_text(json.dumps(dict(before="fail", exit=0,
            results={"TestWelcome": "pass", "TestSkip": "skip", "Unrelated": "pass"})))
        return dict(source="facts.json", expected={"before": "fail"}, test_map={
            "empty": dict(condition="Пустая версия", test="TestWelcome"),
            "skip": dict(condition="Отложенный", test="TestSkip"),
            "missing": dict(condition="Отсутствует", test="TestOther"),
            "scope": dict(condition="1.2 Интеграция", test=None),
        })

    def test_named_results(self):
        spec = self.named()
        check = ObservationCheck(self.root, spec)
        text = check.facts()["answer"]
        self.assertIn("Пустая версия", text)
        self.assertNotIn("Unrelated", text)
        self.assertIn("TestWelcome", text)
        actual = dict(before="match", empty="match", skip="unknown", missing="unknown", scope="unknown")
        result = check.evaluate(json.dumps(dict(verdicts=actual)))
        report = result["observation_check"]
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["suite"]["pass"], 2)
        self.assertEqual(report["conclusion"], "unknown")
        self.assertEqual({k:v["result"] for k,v in report["table"].items()},
                         dict(empty="pass", skip="skip", missing="missing", scope="unassigned"))
        self.assertNotIn("agent_note", result)
        self.assertIn("TestWelcome", result["answer"])
        self.assertIn("1.2 Интеграция", result["answer"])
        self.file.write_text("{}")
        stale = check.evaluate("{}")
        self.assertEqual(stale["observation_check"]["issues"], ["source_changed"])
        self.assertEqual(stale["answer"], "")
        self.assertNotIn("table", stale["observation_check"])

    def test_named_claims(self):
        spec = self.named()
        spec["test_map"] = {"empty": spec["test_map"]["empty"]}
        check = ObservationCheck(self.root, spec)
        good = dict(work="match", verdicts=dict(empty="match", before="match"))
        self.assertEqual(check.evaluate(json.dumps(good))["observation_check"]["status"], "passed")
        for bad in (good | dict(work="Пустая версия не проверялась"),
                    good | dict(work="unknown"), good | dict(verdicts=dict(before="match")),
                    good | dict(verdicts=dict(empty="unknown", before="match")),
                    good | dict(verdicts=dict(empty="match", before="match", extra="match"))):
            result = check.evaluate(json.dumps(bad))
            self.assertEqual(result["observation_check"]["status"], "failed")
            self.assertNotIn("agent_note", result)
            self.assertNotIn("не проверялась", result["answer"])
        self.file.write_text('{"before":"fail","exit":1,"results":{"TestWelcome":"fail"}}')
        check = ObservationCheck(self.root, spec)
        self.assertEqual(check.evaluate(json.dumps(good))["observation_check"]["disputed"], ["empty"])
        self.file.write_text('{"before":"fail","exit":1,"results":{"TestWelcome":"pass"}}')
        report = ObservationCheck(self.root, spec).evaluate(json.dumps(good))["observation_check"]
        self.assertEqual(report["conclusion"], "mismatch")
        self.assertEqual(report["status"], "failed")

    def test_named_input(self):
        spec = self.named()
        for bad in ({}, None, {"before": spec["test_map"]["empty"]},
                    {"x":dict(condition="bad", test="")}, {"x":dict(condition="bad\n", test=None)},
                    {"x":dict(condition="missing key")}, {"x":dict(condition="extra", test=None, result="pass")}):
            with self.assertRaises(ValueError):
                ObservationCheck(self.root, spec | dict(test_map=bad))
        for raw in ('{}', '{"exit":true,"results":{}}', '{"exit":0,"results":{"x":"ok"}}',
                    '{"exit":0,"results":{"x":"pass","x":"fail"}}', '{"exit":0,"results":{"x":"fail"}}'):
            self.file.write_text(raw)
            with self.assertRaises(ValueError):
                ObservationCheck(self.root, spec)

    def test_named_turn(self):
        spec = self.named()
        spec["test_map"]["second"] = dict(condition="Второе условие", test="TestWelcome")
        rpc, reader = Mock(), Mock()
        reader.project.root = self.root
        reader.call.return_value = dict(complete=True, version="v1", mode="full",
            assignment=assignments.prepare("verify", ["contract"], "Task", [], True))
        client = Harness(rpc, "thread")
        request = dict(operation="handoff", change="demo", task="1.1", action="verify",
                       goal="Verify", observation_check=spec)
        result = client.turn(reader, request)
        rpc.request.assert_not_called()
        self.assertIsNone(client.previous)
        self.assertFalse(client.provided)
        self.assertNotIn("delivery", result)
        self.assertFalse(result["model_called"])
        rows = result["observation_check"]["table"]
        self.assertEqual(rows["empty"]["result"], rows["second"]["result"])
        with self.assertRaises(ValueError):
            client.turn(reader, request | dict(action="plan"))

    def test_local_facts(self):
        spec = self.named()
        check = ObservationCheck(self.root, spec)
        result = check.facts()
        report = result["observation_check"]
        self.assertEqual(report["status"], "generated")
        self.assertEqual(report["conclusion"], "unknown")
        self.assertNotIn("sources", report)
        self.assertFalse(result["authorized"])
        self.assertEqual(result["answer"], check.evaluate("{}")["answer"])
        self.file.write_text('{"exit":1,"results":{"TestWelcome":"fail"}}')
        stale = check.facts()
        self.assertEqual(stale["answer"], "")
        self.assertEqual(stale["observation_check"]["issues"], ["source_changed"])
        fail = ObservationCheck(self.root, spec).facts()["observation_check"]
        self.assertEqual(fail["conclusion"], "mismatch")
        self.assertEqual(fail["status"], "generated")

    def test_local_stream(self):
        reader = Mock()
        reader.project.root = self.root
        reader.call.return_value = dict(complete=True, version="v1", assignment={"action":"verify"})
        line = json.dumps(dict(operation="context", change="demo", task="1.1",
                               action="verify", goal="Verify", observation_check=self.named()))
        with patch("spydell.codex.session") as session, redirect_stdout(StringIO()) as out:
            self.assertEqual(run(reader, [line, line], None, False), 0)
            session.assert_not_called()
            self.assertEqual(len(out.getvalue().splitlines()), 2)
            client = session.return_value.__enter__.return_value
            client.compact.return_value = {"compacted": True}
            compact = '{"compact":true}'
            self.assertEqual(run(reader, [compact, line, compact], None, False), 0)
            session.assert_called_once()
            self.assertEqual(client.compact.call_count, 2)
            client.turn.assert_not_called()

    def plan_setup(self):
        path = self.root / "source.go"
        path.write_text("hidden\nfunc Start() {\n    run()\n}\nprivate\n")
        spec = dict(self.spec, excerpt=dict(path=path.name, first=2, last=4, anchor="func Start() {"))
        reader = Mock()
        reader.project.root = self.root
        reader.call.return_value = dict(complete=True, version="v1", mode="full",
            assignment=assignments.prepare("plan", ["user"], "Task", [], True))
        client = Harness(Mock(), "thread")
        client.rpc.request.return_value = dict(turn=dict(id="t"))
        client._finish = Mock(side_effect=lambda *a, **kw: dict(answer="План", compacted=False, rereads=[]))
        opts = dict(operation="handoff", change="demo", task="1.1", action="plan",
                    goal="Plan", plan_context=spec)
        return path, client, reader, opts

    def test_plan_context(self):
        path, client, reader, opts = self.plan_setup()

        def run():
            result = client.turn(reader, opts)
            params = client.rpc.request.call_args.args[1]
            self.assertNotIn("outputSchema", params)
            self.assertEqual(result["agent_note"], "План")
            self.assertNotIn("План", result["answer"])
            report = result["observation_check"]
            self.assertEqual(report["status"], "generated")
            self.assertEqual(report["verdicts"], self.verdicts)
            text = params["input"][0]["text"]
            for field in ("hidden", "private", "только JSON", "verdicts"):
                self.assertNotIn(field, text)
            return report["sources"], text

        sources, text = run()
        self.assertIn("run()", text)
        self.assertIn(path.name, sources["sent"])
        reused, text = run()
        self.assertEqual(reused["reused"], sources["sent"])
        self.assertNotIn("run()", text)
        client.compacted(dict(method="thread/compacted", params=dict(threadId="thread")))
        self.assertIn("run()", run()[1])
        path.write_text(path.read_text().replace("run()", "save()"))
        self.assertIn("save()", run()[1])
        opts["plan_context"]["excerpt"]["last"] = 3
        self.assertIn("save()", run()[1])

    def test_plan_boundaries(self):
        path, client, reader, opts = self.plan_setup()
        (self.root / "other.go").symlink_to(path)
        spec = opts["plan_context"]
        for diff in (dict(first=True), dict(last=6), dict(first=0), dict(last=1),
                     dict(anchor="Start"), dict(path="other.go"), dict(path="../source.go"),
                     dict(path=str(path)), dict(path=".git/config"), dict(extra=True)):
            with self.subTest(diff=diff), self.assertRaises(ValueError):
                client.turn(reader, opts | dict(plan_context=spec | dict(excerpt=spec["excerpt"] | diff)))
        for diff in (dict(observation_check=self.spec), dict(action="verify"),
                     dict(plan_context=None), dict(plan_context=self.spec),
                     dict(plan_context=spec | dict(test_map={})), dict(plan_context=spec | dict(expected={}))):
            with self.subTest(diff=diff), self.assertRaises(ValueError):
                client.turn(reader, opts | diff)
        client.rpc.request.assert_not_called()

    def test_plan_drift(self):
        path, client, reader, opts = self.plan_setup()
        client._finish.side_effect = lambda *a, **kw: dict(answer=" ", compacted=False, rereads=[])
        result = client.turn(reader, opts)
        self.assertEqual(result["observation_check"]["issues"], ["empty_plan"])

        def change(*args, **kwargs):
            path.write_text(path.read_text() + "changed\n")
            return dict(answer="План", compacted=False, rereads=[])

        client._finish.side_effect = change
        result = client.turn(reader, opts)
        self.assertEqual(result["observation_check"]["issues"], ["source_changed"])
        self.assertFalse(result["answer"])
        self.assertNotIn("agent_note", result)
