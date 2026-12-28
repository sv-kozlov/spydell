"""Regression checks against the committed, unmodified historical evidence."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.experience import replay, sources, sync

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "docs/.spydell/agent-workflow/artifacts/stage-4-evidence.json"
TOTALS = {
    "frozen": 953811,
    "retest": 919003,
    "final": 959469,
    "recheck4": 234985,
    "scoped4": 234691,
}
DATA = json.loads((ROOT / ARCHIVE).read_text())


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / "state"
        self.root = Path(tmp.name) / "project"
        self.root.mkdir()

    def cycle(self, root, files, series=()):
        return sync.run(
            root,
            "sync",
            self.state,
            files,
            series=series,
            trigger="schedule",
            max_files=10,
            max_ms=5000,
            max_bytes=2**24,
            full=False,
        )

    def test_archive(self):
        probe = sources.inspect(ROOT, [ARCHIVE])["sources"][0]
        self.assertEqual(probe["format"], "sessions_archive")
        self.assertEqual(probe["series_count"], 5)
        report = replay.compare(ROOT, ARCHIVE)
        self.assertEqual(set(report["series"]), set(TOTALS))
        for name, total in TOTALS.items():
            r = report["series"][name]
            self.assertEqual(r["observed_tokens"], total)
            self.assertEqual(
                r["turns"], 42 if name in ("frozen", "retest", "final") else 12
            )
            self.assertEqual(r["complete_pairs"], 18 if r["records"] == 36 else 3)
            self.assertEqual(r["assessment"], "partial")
            self.assertIsNone(r["recommendation"])
            self.assertTrue(all(g["decision"] is None for g in r["groups"]))
        for name, expected in zip(("frozen", "retest", "final"), (28, 30, 28)):
            m = report["series"][name]["session_checks"]
            self.assertEqual(m["base"]["matched"], 30)
            self.assertEqual(m["candidate"]["matched"], expected)
            self.assertEqual(m["candidate"]["expected"], 30)
        self.assertIn("transport_unconfirmed", report["series"]["retest"]["issues"])
        self.assertNotIn("answer_mismatch", report["series"]["retest"]["issues"])
        self.assertIn("answer_mismatch", report["series"]["final"]["issues"])
        self.assertEqual(
            report["series"]["recheck4"]["session_checks"]["candidate"]["answers"],
            {"stop/stop": 1, "go/stop": 2},
        )
        r = report["series"]["retest"]["session_checks"]
        self.assertEqual(
            (r["base"]["tokens"], r["candidate"]["tokens"]), (379046, 322746)
        )
        self.assertEqual(r["transport"]["cli"]["witnessed"], 1)
        self.assertEqual(r["transport"]["mcp"]["witnessed"], 3)
        final = report["series"]["final"]["session_checks"]
        self.assertEqual(
            (
                final["base"]["tokens_without_handoff"],
                final["candidate"]["tokens_without_handoff"],
            ),
            (252624, 216494),
        )
        self.assertEqual(
            final["candidate"]["mismatches"], ["handoff/1/A", "handoff/2/A"]
        )

    def test_no_raw_answers_or_billing(self):
        r = self.cycle(ROOT, [ARCHIVE])
        self.assertFalse(r["jobs"])
        self.assertEqual(len(next(iter(r["comparisons"].values()))["series"]), 5)
        again = self.cycle(ROOT, [], [ARCHIVE])
        self.assertFalse(again["changed"])
        self.assertEqual(again["metrics"]["read_bytes"], 0)
        state = next(self.state.glob("*.json")).read_text()
        self.assertNotIn(DATA["final"]["results"][0]["turns"][0]["prompt"], state)
        self.assertNotIn("reasoning_output_tokens", state)

    def test_standalone_session_is_not_a_ledger(self):
        rows = DATA["final"]["results"]
        (self.root / "results.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows + rows)
        )
        r = self.cycle(self.root, ["results.jsonl"])
        self.assertFalse(r["jobs"])
        comp = next(iter(r["comparisons"].values()))
        self.assertEqual(comp["records"], 36)
        self.assertEqual(comp["observed_tokens"], 959469)
        self.assertIn("no_plan", comp["issues"])
        self.assertIsNone(comp["complete_pairs"])

    def test_short_plan_order_only(self):
        plan = DATA["scoped4"]["plan"]
        self.assertEqual(sources.describe([plan])["format"], "handoff_order")
        folder = self.root / "trial"
        folder.mkdir()
        (folder / "plan.json").write_text(json.dumps(plan))
        rows = DATA["scoped4"]["results"]
        (folder / "results.jsonl").write_text(json.dumps(rows[::-1]))
        r = replay.compare(self.root, "trial")
        self.assertEqual(r["complete_pairs"], 3)
        self.assertIn("order_only", r["issues"])
        self.assertIsNone(r["method"])
        self.assertIsNone(r["session_checks"]["candidate"]["expected"])
        (folder / "plan.json").write_text(
            json.dumps(dict(plan, order=["baseline"] * 6))
        )
        self.assertIn("invalid_plan", replay.compare(self.root, "trial")["issues"])

    def test_read_error_and_recovery_with_real_archive(self):
        with patch("spydell.experience.sync.time.time", return_value=10) as clock:
            with patch("spydell.experience.sources.read", side_effect=OSError):
                self.assertEqual(
                    self.cycle(ROOT, [ARCHIVE])["exceptions"][0]["code"], "unavailable"
                )
            self.assertEqual(self.cycle(ROOT, [ARCHIVE])["metrics"]["read_bytes"], 0)
            clock.return_value = 4000
            self.assertEqual(len(self.cycle(ROOT, [ARCHIVE])["comparisons"]), 1)

    def test_bad_turn_is_not_a_pass(self):
        item = json.loads(json.dumps(DATA["final"]))
        row = next(
            r
            for r in item["results"]
            if r["case"] == "local" and r["variant"] == "baseline"
        )
        row["turns"][-1]["answer"] = '{"A":"stop","A":"go","B":"go"}'
        report = replay.compare_export(self.root, [{"final": item}])["series"]["final"]
        self.assertEqual(report["session_checks"]["base"]["matched"], 28)
        self.assertEqual(report["session_checks"]["base"]["unreadable"], 1)
        self.assertIn("quality_unconfirmed", report["issues"])

    def test_a1_scope_and_matrix(self):
        from spydell import trace
        from spydell.experience import observations as obs
        from evals.recheck_a1 import EXPECTED_CHECKS, expected_gaps, historical_project

        root = self.enterContext(historical_project())
        change = "own-agent-workflow"
        recorded, build, _ = trace._legacy(
            root / "openspec/changes" / change / "acceptance.md", "acceptance.md", []
        )
        bound = obs.capture(root, change, build=build)
        report = obs.report(bound, root)["data"]
        self.assertEqual(report["scope"], "full")
        self.assertFalse(report["build_mismatch"])
        self.assertEqual(report["current"], recorded == bound["answer"]["revision"])
        if not report["current"]:
            self.assertFalse(report["evidence_complete"])
            self.assertGreater(report["evidence_issues"], 0)
            self.assertEqual(obs.summary([obs.report(bound, root)])["observed_checks"], 0)
        self.assertEqual(report["ambiguous_matrix_lines"], [])
        checks = report["checks"]
        self.assertEqual(len(checks), EXPECTED_CHECKS)
        self.assertEqual({k for k, v in checks.items() if v["status"] == "missing"},
                         {obs.ident(k) for k in expected_gaps(recorded)})
        self.assertEqual(
            obs.report(bound, self.root)["data"]["scope_reason"], "different_root"
        )
        stale = obs.report(obs.capture(root, change, build="dev12"), root)
        self.assertFalse(stale["data"]["current"])
        self.assertFalse(stale["data"]["evidence_complete"])
        self.assertEqual(obs.summary([stale])["observed_checks"], 0)
        other = obs.capture(ROOT, "generate-task-context", build="wrong")
        self.assertTrue(obs.report(other, ROOT)["data"]["build_mismatch"])

    def test_selected_cycles_record_plan_before_execution(self):
        from evals import compare_cycles as cycles

        folder = self.root / "trial"
        cli = self.root / "fake-cli"
        cli.touch()

        def run(name, version, cli):
            pairs = json.loads((folder / "manifest.json").read_bytes())["planned_pairs"]
            self.assertEqual([p["profile"] for p in pairs], ["handoff"] * 3)
            return {
                "runs": [{"usage": {"input_tokens": 10, "output_tokens": 5}, "exit": 0}]
                * 2,
                "checks": {"scope": True},
                "inputs": pairs[0]["inputs"],
            }

        with (
            patch(
                "sys.argv",
                [
                    "compare_cycles",
                    "--base",
                    str(self.root),
                    "--cli",
                    str(cli),
                    "--out",
                    str(folder),
                    "--profile",
                    "handoff",
                ],
            ),
            patch.object(cycles.shutil, "which", return_value="sandbox-exec"),
            patch.object(cycles, "replay", return_value=True),
            patch.object(cycles.subprocess, "check_output", return_value="version"),
            patch.object(cycles, "tree", return_value="tree"),
            patch.object(cycles, "trial", side_effect=run),
            patch("builtins.print"),
        ):
            cycles.main()
        report = replay.compare(self.root, "trial")
        self.assertEqual((report["expected"], report["complete_pairs"]), (6, 3))
        self.assertIn("missing_ledger", report["issues"])
        self.assertIsNone(report["groups"][0]["decision"])
        (folder / "handoff-2-base.json").unlink()
        path = folder / "handoff-3-candidate.json"
        row = json.loads(path.read_bytes())
        row["manifest_digest"] = "other"
        path.write_text(json.dumps(row))
        report = replay.compare(self.root, "trial")
        self.assertEqual((report["missing"], report["complete_pairs"]), (1, 1))
        self.assertIn(
            "manifest_digest_mismatch", report["pairs"][2]["candidate"]["issues"]
        )

    def test_denied_archive_and_restart(self):
        import subprocess
        import sys

        copy = self.root / "stage.json"
        copy.write_bytes((ROOT / ARCHIVE).read_bytes())
        copy.chmod(0)
        try:
            if not os.access(copy, os.R_OK):
                result = self.cycle(self.root, ["stage.json"])
                self.assertEqual(result["exceptions"][0]["code"], "access_denied")
                self.assertFalse(result["comparisons"])
        finally:
            copy.chmod(0o600)
        # Exit after the heartbeat, before the next checkpoint. No signal to
        # any process outside this test and no invocation of the model runner.
        script = """
import os,sys
from pathlib import Path
from spydell.experience import sources,sync
sources.read=lambda *a,**kw: os._exit(73)
sync.run(Path(sys.argv[1]),"sync",Path(sys.argv[2]),["stage.json"],
         full=True,max_files=5,max_bytes=2**24,max_ms=5000)
"""
        child = subprocess.run(
            [sys.executable, "-B", "-c", script, str(self.root), str(self.state)],
            cwd=ROOT,
            check=False,
            timeout=20,
        )
        self.assertEqual(child.returncode, 73)
        self.assertEqual(
            sync.run(self.root, "status", self.state)["health"], "unfinished"
        )
        self.assertEqual(len(self.cycle(self.root, ["stage.json"])["comparisons"]), 1)
        self.assertEqual(sync.run(self.root, "status", self.state)["health"], "current")
