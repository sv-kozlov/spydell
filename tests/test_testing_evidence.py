"""Public status contract against a compiled plan and real history."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from spydell.testing import history, store
from spydell.testing.evidence import summarize
from tests.test_testing import FIXTURES, TestingProject, digest


class EvidenceProject(TestingProject):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(
            patch.dict(os.environ, SPYDELL_TEST_HOME=str(Path(tmp.name).resolve()))
        )
        self.project = self.reader.project
        self.state = store.load(self.project, self.change)
        self.doc = json.loads((FIXTURES / "run.json").read_text())
        self.doc["revision"] = self.state["revision"]
        self.flow, self.direct = self.doc["attempts"]
        self.flow.update(adapter="web-tests", test="records.retry.e2e")
        self.direct.update(
            adapter="browser-cases",
            test="records.retry.card",
            case_revision=digest(self.card),
            channel="browser",
        )
        self.reopen = {
            "id": "reopen",
            "status": "passed",
            "observed": "Одна запись",
            "proof": "artifact:card-42/3",
        }

    def record(self):
        history.save(self.project, self.state, self.doc, "lab", trusted=True)

    def summary(self, selection=None):
        runs = history.history(self.project, self.state)
        return summarize(self.state, runs, "build-18", selection)


class Evidence(EvidenceProject):
    def test_direct_missing(self):
        self.record()
        result = self.summary()
        self.assertEqual(
            result["counts"], {"passed": 1, "failed": 0, "blocked": 0, "missing": 1}
        )
        self.assertEqual(result["scenarios"], {"total": 1, "passed": 0})
        direct = result["obligations"][0]
        self.assertEqual(
            (direct["reason"], direct["step_id"]), ("missing_step", "reopen")
        )
        self.assertFalse(result["complete"])

        self.direct["steps"].append(self.reopen)
        self.direct.update(attempt_id="a3", execution_id="card-43")
        self.doc.update(run_id="lab-43", attempts=[self.direct])
        self.record()
        result = self.summary()
        self.assertTrue(result["complete"])
        self.assertEqual(result["counts"]["passed"], 2)
        self.assertEqual(result["scenarios"], {"total": 1, "passed": 1})

    def test_mixed_build_versions(self):
        self.doc["attempts"] = [self.flow]
        self.record()
        self.direct["steps"].append(self.reopen)
        self.doc.update(run_id="lab-43", attempts=[self.direct])
        self.doc["versions"]["web"] = "w19"
        self.record()
        selection = [
            dict(
                check_id=a["check_id"],
                environment=a["environment"],
                stage=a["stage"],
                run_id=run,
                attempt_id=a["attempt_id"],
                reason="Приёмка",
            )
            for run, a in (("lab-42", self.flow), ("lab-43", self.direct))
        ]
        with self.assertRaisesRegex(ValueError, "build_versions"):
            self.query(
                "publish",
                build=self.doc["build"],
                revision=self.state["revision"],
                selection=json.dumps(selection),
            )
        result = self.query("status", build=self.doc["build"])
        self.assertFalse(result["complete"])
        self.assertEqual(result["counts"]["missing"], 2)
        self.assertEqual(result["scenarios"]["passed"], 0)
        for row in result["obligations"]:
            self.assertEqual(row["reason"], "build_versions")
            self.assertEqual(row["attempts"][0]["reported"], "passed")

    def test_variant_gap(self):
        self.catalog["environments"]["lab-firefox"] = {
            "target": "lab",
            "browser": "firefox",
        }
        self.plan["checks"]["test_retry_e2e"]["environments"].append("lab-firefox")
        self.save()
        self.state = store.load(self.project, self.change)
        self.doc.update(revision=self.state["revision"], attempts=[self.flow])
        self.record()
        self.doc.update(run_id="second")
        self.flow.update(attempt_id="a3", execution_id="flow-43")
        self.record()
        self.doc.update(run_id="old", build="build-17")
        self.flow.update(
            environment="lab-firefox", attempt_id="a4", execution_id="flow-44"
        )
        self.record()
        result = self.summary()
        self.assertEqual(result["counts"]["passed"], 1)
        _, chromium, firefox = result["obligations"]
        self.assertEqual(len(chromium["attempts"]), 2)
        self.assertEqual(firefox["reason"], "wrong_build")

    def test_stale_card(self):
        self.direct["steps"].append(self.reopen)
        self.record()
        self.card["steps"][2]["expect"] = "Одна запись с фотографией"
        self.save()
        self.state = store.load(self.project, self.change)
        direct, flow = self.summary()["obligations"]
        self.assertEqual(
            (direct["reason"], flow["reason"]), ("stale_card", "stale_plan")
        )

    def test_conditions(self):
        self.direct["steps"].append(self.reopen)
        for key, value in (
            ("adapter", "stub"),
            ("test", "other"),
            ("method", "e2e"),
            ("executor", "agent"),
            ("environment", "other"),
            ("stage", "local"),
            ("channel", "api"),
            ("channel", None),
        ):
            with self.subTest(key=key, value=value):
                modified = dict(self.direct, **{key: value})
                run = {
                    "doc": dict(self.doc, attempts=[modified]),
                    "trusted": True,
                    "sources": ["lab"],
                    "digest": "fixture",
                }
                result = summarize(self.state, [run], "build-18")
                self.assertEqual(result["counts"]["passed"], 0)
        history.save(self.project, self.state, self.doc, "unverified")
        self.assertEqual(self.summary()["obligations"][0]["reason"], "untrusted_source")

    def test_mixed_outcome(self):
        self.direct.update(status="blocked")
        self.direct["steps"][1].update(status="failed", observed="Список пуст")
        self.direct["steps"].append(
            {"id": "reopen", "status": "blocked", "reason": "Нет записи"}
        )
        self.record()
        result = self.summary()
        self.assertEqual(
            result["counts"], {"passed": 1, "failed": 1, "blocked": 0, "missing": 0}
        )
        self.assertEqual(result["scenarios"]["passed"], 0)
        direct = result["obligations"][0]
        self.assertEqual(direct["step_id"], "retry")
        self.assertEqual(direct["blocked_steps"], ["reopen"])

    def test_no_splicing(self):
        self.record()
        self.direct.update(steps=[self.reopen], attempt_id="a3", execution_id="other")
        self.doc.update(run_id="second", attempts=[self.direct])
        self.record()
        self.assertEqual(self.summary()["counts"]["missing"], 1)
        self.direct["steps"] = [
            {"id": s["id"], "status": "passed"} for s in self.card["steps"]
        ]
        self.doc.update(run_id="third")
        self.record()
        self.assertEqual(self.summary()["counts"]["missing"], 1)

    def test_interruption(self):
        self.flow.update(status="interrupted")
        self.direct.update(status="blocked", steps=[], reason="Стенд недоступен")
        self.record()
        direct, flow = self.summary()["obligations"]
        self.assertEqual(
            (direct["status"], direct["reason"]), ("blocked", "Стенд недоступен")
        )
        self.assertEqual((flow["status"], flow["reason"]), ("missing", "interrupted"))

    def test_conflicting_evidence(self):
        self.record()
        self.flow.update(status="failed")
        history.save(self.project, self.state, self.doc, "other", trusted=True)
        result = self.summary()
        flow = result["obligations"][1]
        self.assertEqual((flow["status"], flow["reason"]), ("missing", "conflict"))
        self.assertEqual({a["sources"][0] for a in flow["attempts"]}, {"lab", "other"})

    def test_select_retry(self):
        self.direct["steps"].append(self.reopen)
        self.flow.update(status="failed")
        self.record()
        self.flow.update(attempt_id="a3", execution_id="flow-43", status="passed")
        self.doc.update(run_id="second", attempts=[self.flow])
        self.record()
        result = self.summary()
        self.assertFalse(result["complete"])
        self.assertEqual(result["obligations"][1]["reason"], "selection_required")
        choice = {
            "check_id": "test_retry_e2e",
            "stage": "integrated",
            "environment": "lab-chromium",
            "run_id": "second",
            "attempt_id": "a3",
            "reason": "Повтор после сброса стенда",
        }
        self.assertTrue(self.summary([choice])["complete"])
        for invalid in (
            [dict(choice, reason=" ")],
            [choice, choice],
            [dict(choice, stage="other")],
            [dict(choice, attempt_id="a1")],
        ):
            with self.assertRaisesRegex(ValueError, "selection"):
                self.summary(invalid)

    def test_independent_execution(self):
        self.direct["steps"].append(self.reopen)
        self.direct["execution_id"] = self.flow["execution_id"]
        self.record()
        direct, flow = self.summary()["obligations"]
        self.assertEqual(
            (direct["status"], direct["reason"]), ("missing", "shared_execution")
        )
        self.assertEqual(flow["status"], "passed")

    def test_zero_denominator(self):
        self.state["obligations"] = []
        result = self.summary()
        self.assertFalse(result["complete"])
        self.assertEqual(result["reason"], "no_obligations")
        self.assertEqual(result["scenarios"], {"total": 0, "passed": 0})

    def test_human_record(self):
        assignment = self.plan["checks"]["Q01"]
        assignment.pop("binding")
        del self.catalog["bindings"]["retry.card"]
        assignment.update(executor="human", method="direct_ui")
        self.save()
        self.state = store.load(self.project, self.change)
        self.direct["steps"].append(self.reopen)
        self.direct.update(executor="human", actor="qa")
        self.direct.pop("channel")
        self.doc.update(revision=self.state["revision"], attempts=[self.direct])
        history.save(self.project, self.state, self.doc, "import:ci", trusted=True)
        self.assertEqual(self.summary()["obligations"][0]["reason"], "missing_actor")
        history.save(self.project, self.state, self.doc, "record:qa", trusted=False)
        self.assertEqual(self.summary()["obligations"][0]["reason"], "missing_actor")
        self.doc.update(run_id="human")
        history.save(self.project, self.state, self.doc, "record:qa", trusted=True)
        self.assertEqual(self.summary()["obligations"][0]["status"], "passed")

    def test_direct_never_reuses_e2e(self):
        del self.plan["checks"]["Q01"]["independent_from"]
        self.save()
        self.state = store.load(self.project, self.change)
        self.doc.update(revision=self.state["revision"])
        self.direct["steps"].append(self.reopen)
        self.direct.update(execution_id=self.flow["execution_id"])
        self.record()
        self.assertFalse(self.summary()["complete"])

    def test_run_not_closed(self):
        self.direct["steps"].append(self.reopen)
        self.doc.update(cleanup="unknown", command={"status": "interrupted"})
        self.record()
        result = self.summary()
        self.assertEqual(result["counts"]["passed"], 2)
        self.assertFalse(result["complete"])
        self.assertEqual(result["reason"], "unclosed_run")
        self.assertEqual(
            result["unclosed_runs"],
            [{"run_id": "lab-42", "cleanup": "unknown", "command": "interrupted"}],
        )
