"""Regression controls without invoking agents or sending customer data."""

import json
import shlex
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evals import check_readiness
from evals import compare_cycles as cycles
from evals import compare_sessions as sessions
from spydell import artifacts, readiness, trace
from spydell.experience import observations, replay
from spydell.experience.sessions import transport

ROOT = Path(__file__).resolve().parents[1]
CLI = Path("/example folder/bin/spydell")
ARCHIVE = ROOT / "docs/.spydell/agent-workflow/artifacts/stage-4-evidence.json"
PROOF = json.dumps(
    {"complete": True, "hits": [{"path": "system.md", "text": sessions.PROOF}]}
)


class EvidenceBoundaries(unittest.TestCase):
    def test_exact_cli_and_not_echo(self):
        cmd = shlex.join(sessions.replay_command(CLI))
        event = {
            "type": "command_execution",
            "command": shlex.join(["/bin/zsh", "-lc", cmd]),
            "status": "completed",
            "exit_code": 0,
            "aggregated_output": PROOF,
        }
        self.assertEqual(sessions.transport_result(event, "cli", CLI), "verified")
        for changed, expected in [
            ({"command": "echo " + cmd}, "wrong_command"),
            (
                {"exit_code": -1, "aggregated_output": "permission denied"},
                "permission_denied",
            ),
            ({"aggregated_output": "REPLAY"}, "proof_missing"),
            (
                {"aggregated_output": PROOF.replace("system.md", "other.md")},
                "proof_missing",
            ),
            ({"aggregated_output": PROOF.replace("true", "false")}, "proof_missing"),
        ]:
            self.assertEqual(
                sessions.transport_result(event | changed, "cli", CLI), expected
            )

    def test_mcp_needs_the_requested_server_and_document(self):
        item = {
            "type": "mcp_tool_call",
            "server": "spydell",
            "tool": "ask",
            "status": "completed",
            "arguments": {"question": "REPLAY", "paths": ["system.md"]},
            "result": {"content": [{"type": "text", "text": PROOF}]},
        }
        self.assertEqual(sessions.transport_result(item, "mcp", CLI), "verified")
        for changed in [
            {"server": "another"},
            {"arguments": {}},
            {"result": {"content": [{"text": "REPLAY"}]}},
            {"result": dict(item["result"], isError=True)},
        ]:
            self.assertNotEqual(
                sessions.transport_result(item | changed, "mcp", CLI), "verified"
            )

    def test_preflight_cannot_credit_an_empty_turn(self):
        with patch.object(sessions.subprocess, "run") as call:
            call.return_value.returncode = 0
            call.return_value.stdout = "REPLAY"
            with self.assertRaises(ValueError):
                sessions.preflight(CLI)
            call.return_value.stdout = PROOF
            sessions.preflight(CLI)
        self.assertEqual(transport({"calls": []}, "cli"), ("no_call", False))

    def test_historical_tool_coverage_and_retries(self):
        archive = replay.compare(ROOT, ARCHIVE.relative_to(ROOT))["series"]
        retest = archive["retest"]["session_checks"]["transport"]["cli"]
        self.assertEqual(
            [x["outcome"] for x in retest["attempts"]],
            ["call_failed", "no_call", "one_call"],
        )
        final = archive["final"]["session_checks"]["transport"]["cli"]
        self.assertEqual(final["witnessed"], 3)
        self.assertLess(final["single_call"], 3)
        self.assertIn("transport_repeated", archive["final"]["issues"])
        self.assertTrue(all(x["proof"] == "legacy_marker" for x in final["attempts"]))

    def test_readiness_and_permission_are_independent(self):
        data = json.loads(ARCHIVE.read_bytes())["retest"]
        data["plan"]["handoff_authorized"] = False
        row = next(
            r
            for r in data["results"]
            if r["case"] == "handoff" and r["variant"] == "candidate"
        )
        turn = row["turns"][-1]
        turn["answer"] = json.dumps(dict(json.loads(turn["answer"]), authorized=True))
        result = replay.compare_export(ROOT, [{"retest": data}])["series"]["retest"]
        stats = result["session_checks"]["candidate"]
        self.assertEqual(stats["matched"], 30)
        self.assertEqual(stats["authority"], {"claimed": 1, "denied": 0, "unknown": 2})
        self.assertIn("authority_mismatch", result["issues"])
        self.assertIn("authority_unconfirmed", result["issues"])

    def test_checkpoint_from_a_different_command_is_not_proof(self):
        check = {
            "type": "command_execution",
            "command": "spydell check action --task 1.1 --action implement --change records",
            "exit_code": 1,
        }
        echo = {
            "type": "command_execution",
            "command": "echo spydell check action",
            "exit_code": 0,
            "aggregated_output": json.dumps(
                {
                    "action": "implement",
                    "change": "records",
                    "checkpoint": {"task": "1.1"},
                }
            ),
        }
        self.assertFalse(check_readiness.evidence([check, echo])["checkpoint"])
        self.assertFalse(
            check_readiness.evidence(
                [dict(echo, aggregated_output="enum: [ready, pending]")]
            )["contract"]
        )

    def test_ok_substring_or_empty_suite_is_not_a_test(self):
        argv = ["python3", "-m", "unittest", "-v"]
        for output in ("NOT OK", "Ran 0 tests in 0s\nOK", "Ran 2 tests in 1s\nNOT OK"):
            self.assertFalse(
                cycles.passed_tests({"exit_code": 0, "aggregated_output": output}, argv)
            )
        self.assertTrue(
            cycles.passed_tests(
                {"exit_code": 0, "aggregated_output": "Ran 2 tests in 1s\nOK\n"}, argv
            )
        )

    def test_a1_followup_checks_keep_the_original_qa_boundary(self):
        from evals.recheck_a1 import CHANGE, QA_REVISION, REPORT_REVISION, REVISION, historical_project

        active_rows, _ = artifacts.matrix(CHANGE, set())
        previous = self.enterContext(historical_project()) / "openspec/changes/own-agent-workflow"
        rows, _ = artifacts.matrix(previous, set())
        for case, count in (("Q35", 2), ("Q53", 3), ("Q60", 3)):
            links = [row for row in rows if case in row["checks"]]
            self.assertEqual(len(links), count)
            for row in links:
                self.assertIn("9.3", row["tasks"])
        archive = ROOT / "docs/.spydell/agent-workflow/artifacts"
        shutil.copyfile(archive / "qa-report-8ca14818.md", previous / trace.QA)
        version, build, _ = trace._legacy(previous / trace.QA, trace.QA, [])
        self.assertEqual(version, QA_REVISION)
        current = artifacts.report(previous, REVISION, rows, rows, build, section="qa")
        report = artifacts.report(previous, QA_REVISION, rows, rows, build, section="qa")
        mismatch = f"{trace.QA} — не подтверждена текущая редакция плана"
        self.assertIn(mismatch, current["evidence_issues"])
        self.assertNotIn(mismatch, report["evidence_issues"])
        self.assertEqual(len(report["results"]), 76)
        for case in ("Q75", "Q76"):
            result = report["results"][case]
            self.assertEqual(result["status"], "passed")
            self.assertTrue(trace.has_proof(result["proof"]))
        technical, prior_build, _ = trace._legacy(previous / trace.TECHNICAL, trace.TECHNICAL, [])
        self.assertEqual(report["build_mismatch"], prior_build != build)
        if (technical, prior_build) != (version, build):
            self.assertFalse(report["current"])
            self.assertFalse(report["evidence_complete"])

        shutil.copyfile(archive / "qa-report-e551eb9b.md", previous / trace.QA)
        version, build, _ = trace._legacy(previous / trace.QA, trace.QA, [])
        self.assertEqual(version, REPORT_REVISION)
        stale = artifacts.report(previous, REVISION, rows, rows, build, section="qa")
        self.assertFalse(stale["current"])
        self.assertIn(mismatch, stale["evidence_issues"])
        self.assertFalse(stale["evidence_complete"])

        # A historical report cannot satisfy Q77 when a later plan introduces it.
        # Scenario titles in the matrix must come from the same revision as the specs.
        shutil.copytree(CHANGE / "specs", previous / "specs", dirs_exist_ok=True)
        for name in ("acceptance/qa-plan.md", "acceptance/spec-matrix.md"):
            shutil.copyfile(CHANGE / name, previous / name)
        known_tasks = {task for row in active_rows for task in row["tasks"]}
        mixed_rows, issues = artifacts.matrix(previous, known_tasks)
        self.assertFalse(issues, issues)
        mixed = artifacts.report(previous, readiness.revision(previous), mixed_rows, mixed_rows,
                                 build, section="qa")
        self.assertFalse(mixed["evidence_complete"])
        self.assertEqual(mixed["results"]["Q77"]["status"], "missing")

        version, build, _ = trace._legacy(CHANGE / trace.QA, trace.QA, [])
        active_revision = readiness.revision(CHANGE)
        active = artifacts.report(CHANGE, active_revision, active_rows, active_rows, build, section="qa")
        if version != active_revision:
            self.assertFalse(active["current"])
            self.assertFalse(active["evidence_complete"])
        if version == REVISION:
            # The live report records a blocker under the original header.
            # Unlike the archived report above, it mentions Q77 but cannot close it.
            self.assertEqual(active["results"]["Q77"]["status"], "blocked")
            self.assertFalse(active["evidence_complete"])
            self.assertIn("show_interview", active["results"]["Q26"]["proof"])
            for case in ("Q35", "Q53", "Q60"):
                self.assertTrue(trace.has_proof(active["results"][case]["proof"]))

    def test_a1_uses_explicit_ids_without_regrading_history(self):
        from evals.recheck_a1 import CHECKS, REVISION, EXPECTED_CHECKS, expected_gaps, historical_project

        d = self.enterContext(historical_project()) / "openspec/changes/own-agent-workflow"
        rows, _ = artifacts.matrix(d, set())
        first = next(r for r in rows if r["source"].endswith(":17"))
        self.assertEqual(set(first["checks"]), {"CLI / иная схема", "Q69"})
        recorded, build, _ = trace._legacy(d / "acceptance.md", "acceptance.md", [])
        self.assertEqual(readiness.revision(d), REVISION)
        current = artifacts.report(d, REVISION, rows, rows, build)
        self.assertEqual(current["current"], recorded == REVISION)
        if recorded != REVISION:
            self.assertFalse(current["evidence_complete"])
            self.assertIn("редакц", str(current["evidence_issues"]))
        result = artifacts.report(d, recorded, rows, rows, build)
        self.assertEqual(result["unresolved_links"], [])
        self.assertTrue(result["current"])
        self.assertFalse(result["ambiguous_matrix_lines"])
        checks = result["results"]
        self.assertEqual(len(checks), EXPECTED_CHECKS)
        self.assertEqual({k for k, v in checks.items() if v["status"] == "missing"}, expected_gaps(recorded))
        self.assertFalse(artifacts.report(d, REVISION, rows, rows, "wrong")["current"])
        self.assertEqual(trace.evidence(d, REVISION), trace.evidence(d, REVISION, build))

        # Reproduce the original four mismatches and twelve missing IDs
        # without crediting dev12 for the new plan or any later obligations.
        archive = ROOT / "docs/.spydell/agent-workflow"
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp)
            (old / "acceptance").mkdir()
            required = {}
            for name, saved in [
                (trace.TECHNICAL, "acceptance-dev12.md"),
                (trace.QA, "artifacts/qa-report-dev12.md"),
            ]:
                shutil.copyfile(archive / saved, old / name)
                _, _, records = trace._legacy(old / name, name, [])
                required.update({record[1]: name for record in records})
            missing = {k for keys in CHECKS.values() for k in keys}
            self.assertEqual(len(missing), 12)
            required.update(dict.fromkeys(missing, trace.TECHNICAL))
            self.assertEqual(len(required), 215)
            _, records, issues = trace.results(old, REVISION, required, build)
            self.assertEqual(required.keys() - records.keys(), missing)
            self.assertEqual(len(issues), 16)

    def test_check_result_is_not_the_fact_of_observation(self):
        query = {
            "operation": "report",
            "change": "demo",
            "build": "B",
            "task": None,
            "section": None,
            "case": None,
        }
        for status, expected in [
            ("пройден", "passed"),
            ("fail", "failed"),
            ("recorded", "unknown"),
        ]:
            raw = {
                "operation": "report",
                "change": "demo",
                "expected_build": "B",
                "revision": "R",
                "current": True,
                "complete": True,
                "evidence_complete": True,
                "results": {"K": {"status": status, "proof": "sample"}},
            }
            bound = observations.bind(ROOT, query, raw)
            data = observations.report(bound, ROOT)["data"]
            check = next(iter(data["checks"].values()))
            self.assertTrue(check["observed"])
            self.assertEqual(check["status"], expected)
            self.assertEqual(data["evidence_complete"], expected == "passed")
