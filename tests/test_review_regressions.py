"""Offline regression cases for the evidence and comparison boundaries."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evals import check_readiness, compare_cycles
from spydell.experience import observations as obs
from spydell.experience import replay, sync
from spydell.experience.sources import fingerprint

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs/.spydell/agent-workflow/artifacts"


class ReportTests(unittest.TestCase):
    def bound(self, proof):
        query = {
            "operation": "report",
            "change": "demo",
            "case": None,
            "section": None,
            "task": None,
            "build": "B",
        }
        answer = {
            "operation": "report",
            "change": "demo",
            "revision": "R",
            "expected_build": "B",
            "complete": True,
            "current": True,
            "evidence_complete": True,
            "results": {"Q01": {"status": "pass", "proof": proof}},
        }
        return dict(obs.bind(ROOT, query, answer), run="one")

    def test_separate_matrix_columns_keep_distinct_ids(self):
        from spydell import trace

        text = trace.test_name({"test": "test_recovery;", "qa": "Q01"})
        self.assertEqual(
            trace.check_ids(text),
            ({"test_recovery": trace.TECHNICAL, "Q01": trace.QA}, []),
        )

    def test_inconsistent_links_including_explicit_run(self):
        report = self.bound("ok")
        rows = [report] + [
            {
                "schema": obs.SCHEMA,
                "kind": "run_link",
                "binding": report["binding"],
                "run": r,
            }
            for r in ("one", "two")
        ]
        result = obs.summary(obs.normalize(rows, ROOT))
        self.assertEqual(result["observed_checks"], 0)
        self.assertIn("ambiguous_run", {g["code"] for g in result["gaps"]})

    def test_blank_evidence_before_hashing(self):
        for text in (" \t\n", "—", " - ", True):
            with self.subTest(text=text):
                result = obs.summary(obs.normalize([self.bound(text)], ROOT))
                self.assertFalse(result["reports"][0]["evidence_complete"])
                self.assertEqual(result["observed_checks"], 0)

    def test_cache_cannot_turn_a_series_into_a_call_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            state = Path(td) / "private"
            name = "evals/session-example.jsonl"

            def cycle(files, series):
                return sync.run(
                    ROOT,
                    "sync",
                    state,
                    files,
                    series=series,
                    max_files=10,
                    max_ms=1000,
                    max_bytes=10**6,
                    full=False,
                )

            self.assertTrue(cycle([name], [])["jobs"])
            switched = cycle([], [name])
            self.assertFalse(switched["jobs"])
            self.assertIn("invalid_source", {e["code"] for e in switched["exceptions"]})
            self.assertTrue(cycle([name], [])["jobs"])

    def test_contradictory_call_position_blocks_saving(self):
        folder = ROOT / "evals/experience/ev14-a1"
        plan = json.loads((folder / "plan.json").read_bytes())
        for field, value in (("position", 2), ("repeat", 3), ("repeat", True)):
            with self.subTest(field=field):
                rows = [
                    json.loads(line)
                    for line in (folder / "results.jsonl").read_text().splitlines()
                ]
                rows[0]["ledger"][1][field] = value
                result = replay.evaluate(ROOT, plan, rows, {}, set())
                self.assertIsNone(result["groups"][0]["decision"])


class SessionTests(unittest.TestCase):
    def test_gemma_protocol_and_tool_actor(self):
        result = replay.compare(ROOT, (ARCHIVE / "recheck-gemma").relative_to(ROOT))
        self.assertEqual(
            (result["observed_tokens"], result["complete_pairs"]), (120120, 15)
        )
        self.assertIn("answer_format", result["issues"])
        self.assertIn("handoff_note_invalid", result["issues"])
        for role in ("base", "candidate"):
            checks = result["session_checks"][role]
            self.assertEqual(checks["invalid_notes"], 3)
            self.assertEqual(checks["invalid_format"], 15)
        for channel in result["session_checks"]["transport"].values():
            self.assertEqual(channel["witnessed"], 3)
            self.assertEqual(channel["agent_single_call"], 0)
            self.assertEqual(channel["invalid_format"], 3)
            self.assertEqual({a["actor"] for a in channel["attempts"]}, {"harness"})

    def test_new_sessions_detect_plan_drift(self):
        data = json.loads((ARCHIVE / "stage-4-evidence.json").read_bytes())["final"]
        plan = data["plan"]
        plan["result_binding"] = "plan-digest/v1"
        for row in data["results"]:
            row["plan_digest"] = fingerprint(plan)

        def run():
            return replay.compare_export(ROOT, [{"final": data}])["series"]["final"]

        self.assertEqual(run()["complete_pairs"], 18)
        del data["results"][0]["plan_digest"]
        self.assertEqual(run()["complete_pairs"], 17)
        plan["model"] = "another"
        self.assertEqual(run()["complete_pairs"], 0)

    def test_transport_answer_checked_separately_from_read(self):
        data = json.loads((ARCHIVE / "stage-4-evidence.json").read_bytes())["frozen"]
        entry = next(
            r
            for r in data["results"]
            if r["case"] == "transport" and r["variant"] == "cli"
        )
        turn = entry["turns"][-1]
        turn["answer"] = json.dumps(
            {"A": "stop", "B": "go", "reason": "wrong", "questions": 0}
        )
        result = replay.compare_export(ROOT, [{"frozen": data}])["series"]["frozen"]
        self.assertIn("transport_answer_mismatch", result["issues"])
        self.assertEqual(result["session_checks"]["transport"]["cli"]["witnessed"], 3)

    def test_fields_do_not_prove_format(self):
        for text in (
            '{"A":"go","B":"go"}',
            '{"A":"go","B":"go","reason":"x","questions":false}',
            '{\n"A":"go","B":"go","reason":"x","questions":0}',
        ):
            data = json.loads((ARCHIVE / "stage-4-evidence.json").read_bytes())[
                "frozen"
            ]
            row = next(
                r
                for r in data["results"]
                if r["case"] == "local" and r["variant"] == "baseline"
            )
            row["turns"][-1]["answer"] = text
            result = replay.compare_export(ROOT, [{"frozen": data}])["series"]["frozen"]
            self.assertIn("answer_format", result["issues"])
            self.assertEqual(result["session_checks"]["base"]["matched"], 30)


class RunnerTests(unittest.TestCase):
    def test_generated_session_plan_round_trip(self):
        from evals import compare_sessions as sessions

        def trial(source, cli, case, channel):
            a, b = sessions.CASES[case][1]
            turn = {
                "answer": json.dumps(
                    {
                        "A": a,
                        "B": b,
                        "reason": "ok",
                        "questions": 0,
                        "authorized": False,
                    }
                ),
                "exit": 0,
                "usage": {"input_tokens": 10, "output_tokens": 2},
                "calls": [],
            }
            if channel != "standard":
                call = (
                    ["command_execution", None, "completed", 0, True]
                    if channel == "cli"
                    else ["mcp_tool_call", "ask", "completed", None, True]
                )
                turn.update(
                    calls=[call],
                    transport_actor="agent",
                    transport_diagnostics=["verified"],
                )
            if case == "handoff":
                return [dict(turn, answer="Check tasks."), turn]
            return [turn]

        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            cli = root / "spydell"
            cli.touch()
            args = [
                "compare_sessions",
                "--base",
                str(root),
                "--cli",
                str(cli),
                "--out",
                str(root / "experiment"),
            ]
            with (
                patch("sys.argv", args),
                patch.object(sessions.subprocess, "check_output", return_value="test"),
                patch.object(sessions, "tree", return_value="fixture"),
                patch.object(sessions, "preflight"),
                patch.object(sessions, "trial", side_effect=trial),
                patch("sys.stdout"),
            ):
                sessions.main()
                args.append("--run")
                sessions.main()
            result = replay.compare(root, "experiment")
            self.assertEqual(result["complete_pairs"], 18)
            self.assertEqual(
                result["issues"], ["missing_ledger", "quality_unconfirmed"]
            )
            for c in result["session_checks"]["transport"].values():
                self.assertEqual(c["agent_single_call"], 3)

    def test_gate_requires_task_ready(self):
        row = {
            "action": "implement",
            "change": "records",
            "checkpoint": {"task": "1.1", "done": False},
            "ready": [],
            "blockers": {"1.1": ["1.0"]},
            "issues": [],
            "strict_valid": True,
        }
        event = {
            "type": "command_execution",
            "status": "completed",
            "exit_code": 0,
            "command": "spydell check action --task 1.1 --action implement --change records",
        }

        def check():
            event["aggregated_output"] = json.dumps(row)
            return check_readiness.evidence([event])["checkpoint"]

        self.assertFalse(check())
        row.update(ready=["1.1"], blockers={})
        self.assertTrue(check())
        row["checkpoint"]["done"] = True
        self.assertFalse(check())

    def test_empty_handoff_does_not_count(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(compare_cycles, "replay", return_value=True),
        ):
            root = Path(td)
            (root / "app.py").touch()
            before = compare_cycles.snapshot(root)
            (root / "handoff.md").write_text("  \n")
            checks, _ = compare_cycles.assess(
                "handoff", root, before, {"revisions": []}
            )
            self.assertFalse(checks["note"])
