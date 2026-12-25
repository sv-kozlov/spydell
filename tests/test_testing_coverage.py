"""Existing OpenSpec commands use the full published plan, even for one Q."""

from copy import deepcopy
import json
from unittest.mock import patch

from spydell.artifacts import markdown
from spydell.core import Reader
from spydell.state import Project, Snapshot
from spydell.testing.history import save
from spydell.testing.reporting import published
from tests.test_testing import digest
from tests.test_testing_publish import AcceptanceProject


class Coverage(AcceptanceProject):
    def setUp(self):
        super().setUp()
        (self.accept / "qa-plan.md").write_text(
            "| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| Q01 | Author | Empty | Retry | Saved | Browser | Retry | runner |\n"
        )
        self.snapshot = Snapshot(
            self.package,
            "spydell",
            {"artifacts": []},
            {"state": "all_done", "taskTrackingConfigured": False},
            True,
        )
        self.enterContext(patch.object(Project, "read", return_value=self.snapshot))

    def publish_current(self):
        self.state = self.query()
        (self.accept / "spec-review.md").write_text(
            "Независимое ревью: pass\nПроверенная редакция: " + self.state["revision"]
        )
        self.run_doc.update(revision=self.state["revision"], run_id="current")
        for item in self.selection:
            item["run_id"] = "current"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.publish(self.publish())

    def views(self, build=None):
        args = dict(change=self.change, build=build or self.build)
        return (
            self.reader.execute("coverage", **args),
            self.reader.execute("action", action="verify", **args),
            self.reader.execute("report", case="Q01", **args),
        )

    def test_report_parity(self):
        self.publish_current()
        expected = published(self.project, self.change, self.build)
        views = self.views()
        for view in views:
            self.assertTrue(view["evidence_complete"], view)
            self.assertFalse(view["authorized"])
            for key in (
                "source",
                "counts",
                "scenarios",
                "decisions",
                "findings",
                "gaps",
            ):
                self.assertEqual(view[key], expected[key])
        self.assertEqual(list(views[2]["results"]), ["Q01"])
        self.assertTrue(views[2]["current"])
        for view in self.views("other"):
            self.assertFalse(view["evidence_complete"])
            self.assertIn("wrong_build", str(view["evidence_issues"]))

    def test_filtered_failure(self):
        self.run_doc["attempts"][0]["status"] = "failed"
        self.publish_current()
        views = self.views()
        for view in views:
            self.assertFalse(view["evidence_complete"])
            self.assertEqual(view["counts"]["failed"], 1)
            self.assertEqual(view["scenarios"]["passed"], 0)
            self.assertIn("test_retry_e2e", str(view["evidence_issues"]))
        self.assertEqual(views[2]["results"]["Q01"]["status"], "passed")

        text = markdown(views[2])
        self.assertIn("Пройдено 1 из 2", text)
        self.assertIn("Подтверждено сценариев 0 из 1", text)
        self.assertIn("test_retry_e2e", text)

    def test_multi_environment(self):
        self.catalog["environments"]["tablet"] = self.catalog["environments"][
            "lab-chromium"
        ].copy()
        self.plan["checks"]["Q01"]["environments"].append("tablet")
        self.save()
        card = deepcopy(self.run_doc["attempts"][1])
        card.update(
            environment="tablet",
            execution_id="other",
            attempt_id="other",
            status="failed",
        )
        card["steps"][1]["status"] = "failed"
        self.run_doc["attempts"].append(card)
        self.selection.append(
            dict(self.selection[1], environment="tablet", attempt_id="other")
        )
        self.publish_current()
        views = self.views()
        for view in views:
            self.assertFalse(view["evidence_complete"])
            self.assertEqual(view["counts"]["passed"], 2)
            self.assertIn("tablet", str(view["evidence_issues"]))
        self.assertEqual(views[2]["results"]["Q01"]["status"], "failed")

    def test_missing_variant(self):
        self.publish_current()
        packet = json.loads(self.file.read_text())
        packet["plan"]["obligations"].pop()
        packet["selection"].pop(0)
        run = packet["runs"][0]
        run["doc"]["attempts"].pop(0)
        run["digest"] = digest(run["doc"])
        self.file.write_text(json.dumps(packet))
        for view in self.views():
            self.assertFalse(view["evidence_complete"])
            self.assertIn("plan_mismatch", str(view["evidence_issues"]))
            self.assertEqual(view["counts"]["missing"], 1)

    def test_split_roots(self):
        self.publish_current()
        code = self.root / "source"
        code.mkdir()
        self.qa.rename(code / "qa")
        self.reader = Reader(Project(code, self.root))
        for view in self.views():
            self.assertTrue(view["evidence_complete"], view)

    def test_local_divergence(self):
        self.publish_current()
        self.run_doc["run_id"] = "later"
        self.run_doc["attempts"][0]["status"] = "failed"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        for view in self.views():
            self.assertFalse(view["evidence_complete"])
            self.assertTrue(view["publication_outdated"])
            self.assertIn("publication_outdated", str(view["evidence_issues"]))

    def test_no_legacy_fallback(self):
        self.publish_current()
        self.file.write_text(
            json.dumps(
                dict(
                    revision=self.state["revision"],
                    build=self.build,
                    checks=[
                        dict(id=k, status="passed", proof="legacy")
                        for k in ("test_retry_e2e", "Q01")
                    ],
                )
            )
        )
        for view in self.views():
            self.assertFalse(view["evidence_complete"])

    def test_priority_uses_full_plan_for_mvp(self):
        from types import SimpleNamespace
        from spydell.priorities import schedule

        goal = "Цель проекта: Сохранить запись.\n"
        (self.root / "openspec/priorities.md").write_text(
            goal + "| Инициатива | Эпик | Приоритет | Требует MVP |\n"
            "|---|---|---|---|\n| I | retry-save/save | 1.1 | — |\n"
        )
        tasks = self.package / "tasks.md"
        description = "1.1 Запись. Зависит от — нет."
        tasks.write_text(
            goal + "Главный эпик: save\n## Инициатива I — Данные\n"
            "### Эпик save — Сохранение\nMVP: 1.1\n#### Задача A — Запись\n"
            f"- [x] {description}\n"
        )
        self.snapshot.apply.update(
            taskTrackingConfigured=True,
            tasks=[
                dict(sourcePath=str(tasks), line=7, description=description, done=True)
            ],
        )
        (self.accept / "spec-matrix.md").write_text(
            "| Capability | Requirement | Scenario | Test | Tasks |\n|---|---|---|---|---|\n"
            "| notes | Save | Retry | Q01 | 1.1 |\n"
            "| notes | Save | Retry | test_retry_e2e | |\n"
        )
        self.publish_current()
        catalog = SimpleNamespace(
            project=self.project, names=[self.change], check_current=lambda: None
        )

        def focus():
            queue, _ = schedule(catalog, self.build)
            return queue["epics"]["retry-save/save"]["focus"]

        self.assertEqual(focus()["phase"], "extensions")
        self.run_doc["run_id"] = "changed"
        self.run_doc["attempts"][0]["status"] = "failed"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        changed = focus()
        self.assertEqual(changed["phase"], "verify_mvp")
        self.assertIn("publication_outdated", str(changed["proof_issues"]))
