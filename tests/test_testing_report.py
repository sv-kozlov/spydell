import json
import os
from unittest.mock import patch
from tests.test_testing_publish import AcceptanceProject
from spydell.testing.history import save


class Report(AcceptanceProject):
    def fail_card(self):
        self.run_doc["run_id"] = "later"
        self.run_doc["attempts"] = self.run_doc["attempts"][1:]
        step = self.run_doc["attempts"][0]["steps"][1]
        step["status"] = "failed"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.selection[1]["run_id"] = "later"

    def test_release_separation(self):
        self.publish(self.publish())
        summary = self.query("report", build=self.build)
        self.assertTrue(summary["complete"])
        self.assertFalse(summary["authorized"])
        self.assertEqual(summary["reviews"]["release"], "pending")
        self.assertEqual(summary["reviews"]["qa"], "pending")
        self.assertEqual(summary["reviews"]["independent"], "pending")
        self.assertEqual(summary["reviews"]["content"], "pending")
        self.assertFalse(summary["publication_outdated"])
        self.assertEqual(
            summary, json.loads(self.cli("report", "--build", self.build).stdout)
        )
        self.assertNotIn("cases", summary)
        self.fail_card()
        self.assertTrue(self.query("status", build=self.build)["publication_outdated"])
        self.assertFalse(self.query("report", build=self.build)["complete"])

    def test_mixed_outcome(self):
        self.fail_card()
        self.publish(self.publish())
        report = self.query("report", build=self.build, case="test_retry_e2e")
        self.assertEqual(
            report["counts"], dict(passed=1, failed=1, missing=0, blocked=0)
        )
        self.assertEqual(report["scenarios"]["passed"], 0)
        self.assertEqual(len(report["obligations"]), 1)
        self.assertEqual(report["pending"][0]["step_id"], "retry")
        self.assertEqual(report["pending"][0]["check_id"], "Q01")
        self.assertFalse(report["complete"])
        self.assertEqual(
            report["counts"],
            self.query("status", build=self.build, source="published")["counts"],
        )
        with self.assertRaises(ValueError):
            self.query("report", build=self.build, source="other")

    def test_new_success_after_publication(self):
        self.fail_card()
        self.publish(self.publish())
        self.run_doc["run_id"] = "new"
        self.run_doc["attempts"][0]["steps"][1]["status"] = "passed"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.assertTrue(self.query("status", build=self.build)["publication_outdated"])

    def test_published_versions_checked_against_fresh_history(self):
        self.publish(self.publish())
        original = self.home
        for version, outdated in (("w18", False), ("w19", True)):
            self.home = original / version
            self.home.mkdir(mode=0o700)
            with (
                self.subTest(version=version),
                patch.dict(os.environ, SPYDELL_TEST_HOME=str(self.home)),
            ):
                self.run_doc["versions"]["web"] = version
                self.trust()
                self.assertTrue(self.deliver()["trusted"])
                report = self.query("report", build=self.build)
                self.assertEqual(report["publication_outdated"], outdated)
                self.assertEqual(report["complete"], not outdated)
                status = self.query("status", build=self.build)
                self.assertEqual(status["publication_outdated"], outdated)

    def test_new_card_replaces_old_facts(self):
        from tests.test_testing import digest

        self.card["steps"][0]["expect"] = "No acknowledgement"
        self.save()
        self.state = self.query()
        self.run_doc.update(run_id="new-card", revision=self.state["revision"])
        self.run_doc["attempts"][1]["case_revision"] = digest(self.card)
        for choice in self.selection:
            choice["run_id"] = "new-card"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.publish(self.publish())
        self.assertTrue(self.query("report", build=self.build)["complete"])

    def test_owner(self):
        self.plan["checks"]["Q01"]["owner"] = "qa-team"
        self.save()
        row = self.query("status", build=self.build)["pending"][0]
        self.assertEqual(row["owner"], "qa-team")

    def test_decisions(self):
        self.fail_card()
        decision = dict(kind="qa", actor="qa-1", outcome="blocked", basis="D1")
        finding = dict(
            id="D1",
            check_id="Q01",
            owner="editor",
            run_id="later",
            attempt_id="a2",
            step_id="retry",
            impact="lost ack",
            retest="all consumers",
        )
        notes = dict(
            revision=self.state["revision"],
            build=self.build,
            findings=[finding],
            decisions=[decision],
        )
        path = self.root / "notes.json"
        path.write_text(json.dumps(notes))
        args = dict(
            operation="publish",
            change=self.change,
            build=self.build,
            revision=notes["revision"],
            selection=json.dumps(self.selection),
            review="notes.json",
        )
        preview = self.reader.call("test_query", args)
        self.reader.call("test_record", dict(args, expected=preview["expected"]))
        report = self.query("report", build=self.build)
        self.assertEqual(report["pending"][0]["owner"], "editor")
        self.assertEqual(report["reviews"]["qa"], "blocked")
        incompatible = self.query("report", build="next-build")
        self.assertEqual(incompatible["reviews"]["qa"], "pending")
        self.assertEqual(incompatible["historical_decisions"], [decision])
        self.assertFalse(report["authorized"])
        finding["step_id"] = "save"
        path.write_text(json.dumps(notes))
        with self.assertRaisesRegex(ValueError, "finding"):
            self.reader.call("test_query", args)
