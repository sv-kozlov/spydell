import json
import os
from unittest.mock import patch
from tests.test_testing import TestingProject, FIXTURES, digest


class HistoryProject(TestingProject):
    def setUp(self):
        super().setUp()
        import tempfile

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        from pathlib import Path

        self.home = Path(tmp.name).resolve()
        self.enterContext(patch.dict(os.environ, SPYDELL_TEST_HOME=str(self.home)))
        self.run_doc = json.loads((FIXTURES / "run.json").read_text())
        self.run_doc["revision"] = self.query()["revision"]
        self.run_doc["attempts"][1]["case_revision"] = digest(self.card)
        self.build = self.run_doc["build"]

    def deliver(self, source="ci"):
        (self.root / "run.json").write_text(json.dumps(self.run_doc))
        return self.reader.call(
            "test_record",
            dict(
                change=self.change,
                operation="import",
                revision=self.run_doc["revision"],
                build=self.build,
                source=source,
                path="run.json",
            ),
        )

    def trust(self):
        policy = self.home / "policy.json"
        policy.write_text(
            json.dumps(
                {
                    "projects": {
                        str(self.root): {
                            "builds": {self.build: self.run_doc["versions"]},
                            "sources": {"ci": {"run.json": digest(self.run_doc)}},
                        }
                    }
                }
            )
        )
        policy.chmod(0o600)


class History(HistoryProject):
    def test_import_idempotence(self):
        self.assertEqual(self.deliver()["result"], "stored")
        self.run_doc["attempts"].reverse()
        self.assertEqual(self.deliver("local")["result"], "duplicate")
        self.assertEqual(self.deliver()["attempts"], 2)

    def test_conflicting_evidence(self):
        self.deliver()
        self.run_doc["attempts"][0]["status"] = "failed"
        result = self.deliver()
        self.assertEqual(result["result"], "conflict")
        self.assertEqual(len(result["digests"]), 2)
        self.assertFalse(result["trusted"])

    def test_import_untrusted(self):
        self.assertFalse(self.deliver()["trusted"])
        self.run_doc["attempts"][1]["steps"][1]["id"] = "save"
        with self.assertRaisesRegex(ValueError, "steps"):
            self.deliver()

    def test_partial_run_keeps_steps(self):
        from spydell.testing.history import history

        self.run_doc.pop("run_id")
        self.run_doc["cleanup"] = "unknown"
        self.assertFalse(self.deliver()["trusted"])
        runs = history(self.reader.project, self.query())
        self.assertEqual(len(runs[0]["doc"]["attempts"][1]["steps"]), 2)

    def test_delivery_source(self):
        from spydell.testing.history import history

        self.deliver()
        self.trust()
        self.assertTrue(self.deliver()["trusted"])
        row = history(self.reader.project, self.query())[0]
        self.assertTrue(row["trusted"])
        self.assertEqual(row["sources"], ["import:ci:run.json"])

    def test_diagnostic_retry(self):
        self.run_doc.pop("run_id")
        self.deliver()
        self.run_doc["attempts"].reverse()
        self.assertEqual(self.deliver()["result"], "duplicate")

    def test_local_status(self):
        before = self.query("status", build=self.build)
        self.assertEqual(before["counts"]["missing"], 2)
        self.assertFalse((self.home / "history.sqlite").exists())
        self.run_doc["attempts"][0].update(
            adapter="web-tests", test="records.retry.e2e"
        )
        self.trust()
        self.deliver()
        result = self.cli("status", "--build", self.build)
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(summary, self.query("status", build=self.build))
        self.assertEqual(summary["counts"]["passed"], 1)
        self.assertEqual(summary["scenarios"]["passed"], 0)

    def test_build_avoids_foreign_details_but_sees_conflict(self):
        from spydell.testing.history import history
        from spydell.formats import decode_json

        self.run_doc["build"] = "old"
        self.run_doc["attempts"][0]["proof"] = "other-private-proof"
        from spydell.testing.history import save

        save(self.reader.project, self.query(), self.run_doc, "lab", trusted=True)

        def decode(value):
            self.assertNotIn("other-private-proof", value)
            return decode_json(value)

        with patch("spydell.testing.history.decode_json", decode):
            entry = self.query("status", build=self.build)["obligations"][0]
            self.assertEqual(entry["reason"], "wrong_build")
        self.run_doc["build"] = self.build
        save(self.reader.project, self.query(), self.run_doc, "lab", trusted=True)
        self.assertEqual(len(history(self.reader.project, self.query(), self.build)), 2)

    def test_skip_unrelated_check_same_build(self):
        from spydell.testing.history import history

        self.run_doc.update(revision="earlier", attempts=self.run_doc["attempts"][:1])
        self.run_doc["attempts"][0]["check_id"] = "elsewhere"
        from spydell.testing.history import save

        state = self.query()
        save(self.reader.project, state, self.run_doc, "ci")
        with patch("spydell.testing.history.decode_json", side_effect=AssertionError):
            self.assertEqual(history(self.reader.project, state, self.build), [])
            self.assertEqual(history(self.reader.project, state, check="Q01"), [])
