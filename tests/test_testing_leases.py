import json
import subprocess
import sys
from tests.test_testing_history import HistoryProject
from tests.test_testing_publish import AcceptanceProject
from spydell.testing import leases
from spydell.testing.history import save


class PendingRuns(AcceptanceProject):
    def reserve(self, key, **overrides):
        args = dict(
            change=self.change,
            request_id=key,
            build=self.build,
            revision=self.state["revision"],
        )
        return leases.reserve(self.project, {**args, **overrides}, [key])

    def test_only_current_pending_run_blocks_reports(self):
        self.publish(self.publish())
        self.reserve("other-build", build="another")
        self.reserve("other-plan", revision="another")
        self.reserve("other-change", change="another")
        self.assertTrue(self.query("status", build=self.build)["complete"])
        item = self.reserve("current")
        lost = leases.transition(
            self.project,
            item,
            "outcome_unknown",
            "pending",
            observations=[{"observed": "private-event"}],
        )
        for op, source in (
            ("status", "local"),
            ("report", "local"),
            ("report", "published"),
        ):
            with self.subTest(op=op, source=source):
                result = self.query(op, source=source, build=self.build)
                self.assertFalse(result["complete"])
                self.assertTrue(result["publication_outdated"])
                self.assertEqual(result["reason"], "unclosed_run")
                self.assertEqual(
                    result["unclosed_runs"],
                    [
                        dict(
                            run_id=item["run_id"],
                            command="outcome_unknown",
                            cleanup="pending",
                        )
                    ],
                )
                self.assertNotIn("private-event", json.dumps(result))
        leases.transition(self.project, lost, "failed", "passed")
        self.assertTrue(self.query("report", build=self.build)["complete"])

    def test_running_request_blocks_preview_and_write(self):
        preview = self.publish()
        item = self.reserve("active")
        for token in (None, preview):
            with (
                self.subTest(write=bool(token)),
                self.assertRaisesRegex(ValueError, "unclosed_run"),
            ):
                self.publish(token)
        self.assertFalse(self.file.exists())
        leases.transition(self.project, item, "completed", "passed")
        self.publish(self.publish())

    def test_cleanup_failure_is_listed_once(self):
        item = self.reserve("cleanup")
        doc = dict(self.run_doc, run_id=item["run_id"], cleanup="failed")
        save(self.project, self.state, doc, "lab", trusted=True)
        leases.transition(self.project, item, "cleanup_failed", "failed")
        result = self.query("status", build=self.build)
        self.assertEqual(
            result["unclosed_runs"],
            [dict(run_id=item["run_id"], command="completed", cleanup="failed")],
        )

    def test_retest_waits_for_current_request(self):
        for args in (
            ["init", "-q"],
            ["add", "."],
            [
                "-c",
                "user.name=QA",
                "-c",
                "user.email=qa@example.org",
                "commit",
                "-qm",
                "base",
            ],
        ):
            subprocess.run(["git", *args], cwd=self.root, check=True)
        path = self.root / "server/store/write"
        path.parent.mkdir(parents=True)
        path.touch()
        original = dict(self.run_doc, run_id="before", build="old")
        original["attempts"][1]["steps"][1]["status"] = "failed"
        save(self.project, self.state, original, "lab", trusted=True)
        args = dict(
            from_build="old",
            build=self.build,
            owner="editor",
            defect="bug-1",
            run_id="before",
            attempt_id="a2",
            base="HEAD",
        )
        self.assertEqual(self.query("retest", **args)["status"], "confirmed")
        self.reserve("checking")
        self.assertEqual(self.query("retest", **args)["status"], "open")


class Leases(HistoryProject):
    def setUp(self):
        super().setUp()
        self.project = self.reader.project
        self.request = dict(
            change=self.change,
            build=self.build,
            revision=self.run_doc["revision"],
            environment="lab-chromium",
            suite="regression",
            request_id="req-a",
        )

    def test_resource_exclusion(self):
        code = """import json,sys
from pathlib import Path
from spydell.state import Project
from spydell.testing import leases
try:
 print(leases.reserve(Project(Path(sys.argv[1])), json.loads(sys.argv[2]),['author'])['state'])
except ValueError as e:
 print(e)
"""
        procs = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    code,
                    str(self.root),
                    json.dumps(dict(self.request, request_id=rid)),
                ],
                stdout=subprocess.PIPE,
                text=True,
            )
            for rid in ("a", "b")
        ]
        self.assertCountEqual(
            [p.communicate(timeout=10)[0].strip() for p in procs],
            ["reserved", "resource_busy"],
        )
        self.assertEqual(
            leases.reserve(self.project, self.request, ["other"])["state"], "reserved"
        )

    def test_interrupted_attempt(self):
        reserved = leases.reserve(self.project, self.request, ["author"])
        self.assertEqual(
            reserved["run_id"],
            leases.reserve(self.project, self.request, ["author"])["run_id"],
        )
        with self.assertRaisesRegex(ValueError, "request_conflict"):
            leases.reserve(self.project, dict(self.request, suite="new"), ["author"])
        interrupted = leases.transition(
            self.project, reserved, "outcome_unknown", "unknown"
        )
        (self.accept / "testing.yaml").unlink()
        status = self.query("status", request_id="req-a")
        self.assertEqual(status["state"], "outcome_unknown")
        self.assertEqual(status["version"], interrupted["version"])
        with self.assertRaisesRegex(ValueError, "resource_busy"):
            leases.reserve(
                self.project, dict(self.request, request_id="other"), ["author"]
            )

    def test_resume_unknown(self):
        first = leases.reserve(self.project, self.request, ["author"])
        lost = leases.transition(self.project, first, "outcome_unknown", "unknown")
        args = dict(
            change=self.change,
            operation="reconcile",
            request_id="req-a",
            lease=lost["lease"],
            version=lost["version"],
            outcome="failed",
            proof="lab:receipt",
            cleanup="passed",
            actor="qa",
        )
        with self.assertRaisesRegex(ValueError, "denied"):
            self.reader.call("test_record", args)
        path = self.home / "policy.json"
        path.write_text(
            json.dumps({"projects": {str(self.root): {"reconcile": {"qa": ["mcp"]}}}})
        )
        path.chmod(0o600)
        self.reader.call("test_record", args)
        second = leases.reserve(
            self.project, dict(self.request, request_id="req-b"), ["author"]
        )
        self.assertNotEqual(second["lease"], first["lease"])
        with self.assertRaisesRegex(ValueError, "stale"):
            self.reader.call("test_record", args)
        with self.assertRaisesRegex(ValueError, "busy"):
            leases.reserve(
                self.project, dict(self.request, request_id="req-c"), ["author"]
            )

    def test_dead_process(self):
        code = """import json,sys
from pathlib import Path
from spydell.state import Project
from spydell.testing.leases import reserve
reserve(Project(Path(sys.argv[1])),json.loads(sys.argv[2]),['author'])
import os
os._exit(0)
"""
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                code,
                str(self.root),
                json.dumps(self.request),
            ],
            check=True,
        )
        self.assertEqual(
            self.query("status", request_id="req-a")["state"], "outcome_unknown"
        )
        self.assertEqual(
            self.query("status", build=self.build)["unclosed_runs"][0]["command"],
            "outcome_unknown",
        )
        self.assertEqual(
            leases.reserve(self.project, self.request, ["author"])["state"],
            "outcome_unknown",
        )
