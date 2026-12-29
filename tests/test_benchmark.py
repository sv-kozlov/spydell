"""The paired benchmark never needs a live model in automated tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.experience.cli import run


class Benchmark(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.change = self.root / "openspec/changes/demo"
        self.change.mkdir(parents=True)
        self.task = self.change / "tasks.md"
        self.task.write_text("Task")
        self.opts = dict(change="demo", question="Which task?", model="gpt-6-luna")

    def test_preview_and_scope(self):
        with patch("subprocess.run", side_effect=AssertionError):
            preview = run(self.root, "benchmark", **self.opts)
        self.assertEqual(preview["files"], ["openspec/changes/demo/tasks.md"])
        self.assertEqual(preview["sessions"], 2)
        (self.change / "escape.md").symlink_to(self.task)
        with self.assertRaises(ValueError):
            run(self.root, "benchmark", **self.opts)
        with self.assertRaises(ValueError):
            run(self.root, "benchmark", **dict(self.opts, change="../x"))

    def test_pairing_order_snapshot_and_usage(self):
        from spydell.experience import benchmark
        seen = []
        def fake(cmd, **kw):
            self.assertNotIn("SECRET_EXPECTATION", kw["input"])
            self.assertIn("read-only", cmd)
            self.assertIn("--ignore-user-config", cmd)
            self.assertEqual((kw["cwd"] / "openspec/changes/demo/tasks.md").read_text(), "Task")
            self.task.write_text("New task")
            enabled = any("mcp_servers.spydell" in a for a in cmd)
            seen.append(enabled)
            return self.response(enabled)
        with patch.object(benchmark.subprocess, "run", side_effect=fake):
            result = run(self.root, "benchmark", **self.opts, execute=True, repeat=2,
                         expect=["SECRET_EXPECTATION"])
        self.assertEqual(seen, [False, True, True, False])
        self.assertEqual(result["summary"]["matched_pairs"], 2)
        self.assertEqual(result["summary"]["savings_pct"]["tokens"], 40)
        self.assertEqual(result["summary"]["spydell"]["cached_input"], 40)
        self.assertNotIn("not for output", str(result))

    @staticmethod
    def response(enabled):
        from subprocess import CompletedProcess
        events = [
            {"type": "item.completed", "item": {"type": "mcp_tool_call" if enabled else "command_execution",
                "server": "spydell", "status": "completed", "exit_code": 0, "data": "not for output"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "SECRET_EXPECTATION"}},
            {"type": "turn.completed", "usage": {"input_tokens": 50 if enabled else 90,
                                                 "cached_input_tokens": 20, "output_tokens": 10}}]
        return CompletedProcess([], 0, "\n".join(map(json.dumps, events)))

    def test_no_credit_for_missing_or_ungraded_answers(self):
        with patch("subprocess.run", side_effect=[self.response(False), self.response(True)]):
            report = run(self.root, "benchmark", **self.opts, execute=True)
        self.assertIsNone(report["summary"]["savings_pct"])
        self.assertEqual(report["summary"]["matched_pairs"], 0)
        with patch("subprocess.run", side_effect=[self.response(False), self.response(True)]):
            report = run(self.root, "benchmark", **self.opts, execute=True, expect=["missing"])
        self.assertIsNone(report["summary"]["savings_pct"])

    def test_failure_retains_the_other_arm(self):
        with patch("subprocess.run", side_effect=[OSError(), self.response(True)]):
            report = run(self.root, "benchmark", **self.opts, execute=True, expect=["SECRET_EXPECTATION"])
        self.assertFalse(report["complete"])
        self.assertEqual(report["pairs"][0]["spydell"]["status"], "ok")
        self.assertIsNone(report["summary"]["savings_pct"])

    def test_suite_and_local_sample(self):
        suite = self.root / "questions.json"
        suite.write_text('[{"question":"Q1", "expect":["ok"]}, {"question":"Q2"}]')
        plan = run(self.root, "benchmark", change="demo", suite="questions.json", repeat=2)
        self.assertEqual(plan["sessions"], 8)
        self.assertNotIn("questions.json", plan["files"])
        with self.assertRaises(ValueError):
            run(self.root, "benchmark", change="demo", suite="questions.json", files=["questions.json"])
        folder = self.change / "acceptance"
        folder.mkdir()
        (folder / "spec-matrix.md").write_text(
            "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n"
            "| REQ1 A | OK | retry; Q01 | 1.1 |\n| REQ2 B | Second | abort | 1.1 |\n"
            "| REQ3 C | Third | run | 1.10 |\n")
        plan = run(self.root, "benchmark", change="demo", sample=1)
        self.assertEqual(plan["sessions"], 2)
        self.assertIn("1.1", plan["questions"][0])
        self.assertNotIn("retry", str(plan["questions"]))

    def test_reject_cross_transport(self):
        from spydell.experience.benchmark import _result
        self.assertEqual(_result(self.response(True).stdout, False, [])["status"], "wrong_transport")
        self.assertEqual(_result(self.response(False).stdout, True, [])["status"], "wrong_transport")

    def test_manual_review_is_local_and_rejects_missing_pairs(self):
        with patch("subprocess.run", side_effect=[self.response(False), self.response(True)]):
            report = run(self.root, "benchmark", **self.opts, execute=True)
        path = self.root / "result.json"
        path.write_text(json.dumps(report))
        with patch("subprocess.run", side_effect=AssertionError):
            scored = run(self.root, "score", report="result.json", verdict=["both"])
            self.assertEqual(scored["summary"]["matched_pairs"], 1)
            self.assertEqual(scored["summary"]["savings_pct"]["tokens"], 40)
            scored = run(self.root, "score", report="result.json", verdict=["spydell"])
            self.assertEqual(scored["summary"]["files"]["matched"], 0)
            self.assertIsNone(scored["summary"]["savings_pct"])
            with self.assertRaises(ValueError):
                run(self.root, "score", report="result.json", verdict=[])
            report["pairs"][0]["spydell"]["tokens"] += 1
            path.write_text(json.dumps(report))
            with self.assertRaises(ValueError):
                run(self.root, "score", report="result.json", verdict=["both"])

    def test_failed_attempt_charged_but_not_credited(self):
        from spydell.experience.benchmark import _result, _summary
        stream = self.response(False).stdout
        bad = _result((stream.splitlines()[0] + "\n") * 5 + stream, False, ["SECRET_EXPECTATION"])
        good = _result(stream, False, ["SECRET_EXPECTATION"])
        report = _summary([dict(files=dict(bad, elapsed_ms=42), spydell=dict(good, elapsed_ms=30))])
        self.assertEqual(report["files"]["tokens"], 100)
        self.assertEqual(report["files"]["calls"], 6)
        self.assertIsNone(report["savings_pct"])

    def test_freeze_and_third_arm(self):
        plan = run(self.root, "benchmark", **self.opts, with_guide=True)
        self.assertEqual(plan["sessions"], 3)
        opts = dict(self.opts, with_guide=True, execute=True, expected=plan["manifest"])
        with patch("subprocess.run", side_effect=[self.response(False), self.response(False), self.response(True)]):
            report = run(self.root, "benchmark", **opts)
        self.assertEqual(report["summary"]["guide"]["tokens"], 100)
        (self.root / "report.json").write_text(json.dumps(report))
        scored = run(self.root, "score", report="report.json", verdict=["all"])
        self.assertEqual(scored["summary"]["guide_to_spydell_pct"]["tokens"], 40)
        with patch("subprocess.run", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                run(self.root, "benchmark", **opts, expect=["changed"])
            self.task.write_text("Changed")
            with self.assertRaises(ValueError):
                run(self.root, "benchmark", **opts)
