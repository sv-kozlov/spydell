import json
import tempfile
import unittest
from pathlib import Path

from spydell.experience.sources import describe, inspect, parse, source_path

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_sources(self):
        ledger = inspect(ROOT, ["evals/session-example.jsonl"])["sources"][0]
        self.assertEqual((ledger["records"], ledger["unit"]), (4, "call"))
        for row, expected in [
            ({"type": "turn.completed", "usage": {}}, "turn"),
            ({"type": "result", "session_id": "s", "usage": {}}, "session"),
            ({"schema": "0.8.0"}, "unknown"),
        ]:
            self.assertEqual(describe([row])["unit"], expected)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "in").write_text('{"message":"private_message"}')
            (root / "out").symlink_to(root / "in")
            before = list(root.iterdir())
            result = inspect(root, ["in", "out", "../outside"])
            self.assertNotIn("private_message", json.dumps(result))
            self.assertEqual(result["sources"][1]["gaps"], ["unreadable_or_invalid"])
            self.assertEqual(list(root.iterdir()), before)
            with self.assertRaises(ValueError):
                source_path(root, "../other")

    def test_manifest_and_report(self):
        self.assertIn(
            "starts_not_plan", describe([{"starts": {}, "trees": {}}])["gaps"]
        )
        self.assertEqual(
            describe([{"plan": [], "skills": {}, "policy": ""}])["format"],
            "sessions_plan",
        )
        r = {"results": {}, "revision": "v", "sources": {}, "complete": True}
        self.assertTrue(
            {"build_unconfirmed", "run_unknown", "scope_unknown"}
            <= set(describe([r])["gaps"])
        )
        r.update(expected_build="b", current=True, evidence_complete=True)
        self.assertEqual(describe([r])["gaps"], ["scope_unknown", "run_unknown"])
        self.assertTrue(parse(b'{"ok":1}\n{"tail":')[1])
        with self.assertRaises(ValueError):
            parse(b'{"id":1,"id":2}')

    def test_client_coverage_and_unknown_schema(self):
        for row in (
            {"type": "turn.completed", "turn_id": "t"},
            {"type": "result", "session_id": "s", "usage": {"input_tokens": 2}},
        ):
            self.assertIn("usage_incomplete", describe([row])["gaps"])
        self.assertEqual(
            describe([{"schema": "future/v2", "id": "a", "agent": "lead"}])["format"],
            "unknown",
        )
        self.assertIn(
            "unsupported",
            describe([{"schema": "experience/v1", "kind": "future"}])["gaps"],
        )
        self.assertIn(
            "usage_incomplete",
            describe([{"agent": "lead", "id": "a", "output": 3}])["gaps"],
        )

    def test_pilot_result_and_incomplete_event(self):
        rows, _ = parse((ROOT / "evals/experience/ev14-a1/results.jsonl").read_bytes())
        self.assertEqual(describe(rows)["format"], "trials")
        self.assertEqual(describe(rows[:1])["format"], "trials")
        self.assertIn("needs_plan", describe(rows)["gaps"])
        self.assertIn(
            "ids_missing",
            describe([{"schema": "experience/v1", "kind": "dispatch"}])["gaps"],
        )
