"""One real package, restarted between steps. Only the test's lead writes files."""

import json
import shutil
import unittest
from unittest.mock import patch

from spydell.core import Reader, validate
from spydell.readiness import revision
from spydell.state import Project

if __package__:
    from .test_execution import ROOT, Sandbox, write
else:
    from test_execution import ROOT, Sandbox, write


class Cycle(Sandbox):
    def test_selectors_cannot_force_a_transition(self):
        for key in ("task", "proposed", "action", "paths", "case"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(
                    "execute", {"operation": "next", "change": "records", key: "1.1"}
                )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_resume_from_verified_documents(self):
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        write(self.change / ".openspec.yaml", "schema: spydell\n")
        review = self.change / "acceptance/spec-review.md"
        tasks = self.tasks.read_text().replace(
            "Metrics. Зависит от — нет.", "Metrics. Зависит от 1.1."
        )
        self.tasks.unlink()

        def advance(expected, build=None):
            before = self.snapshot()
            project = Project(self.root)
            args = {"operation": "next", "change": "records"}
            if build:
                args["build"] = build
            with patch.object(Project, "read", wraps=project.read) as read:
                result = Reader(project).call("execute", args)
                read.assert_called_once_with("records")
            self.assertEqual(before, self.snapshot())
            self.assertFalse(result["authorized"])
            self.assertEqual(result["step"], expected, result)
            return result

        self.assertEqual(advance("spec")["artifact"], "qa-plan")
        write(
            self.change / "acceptance/qa-plan.md",
            "QA неприменим — фоновая операция без интерфейса.",
        )
        self.assertEqual(advance("tasks")["artifact"], "tasks")
        write(self.tasks, tasks)
        write(
            self.change / "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n| Retry | Duplicate | retry | 1.1, 1.2 |\n",
        )
        rev = advance("review")["revision"]
        approval = f"Независимое ревью: готово\nПроверенная редакция: {rev}\n"
        write(review, approval)
        self.assertEqual(advance("implement")["checkpoints"]["1.1"]["task"], "1.1")
        write(self.tasks, tasks.replace("[ ]", "[x]", 1))
        self.assertIn("1.2", advance("blocked")["blockers"])
        write(review, approval + f"Проверено 1.1: {rev} proof-1\n")
        self.assertEqual(advance("implement")["task"], "1.2")
        write(self.tasks, tasks.replace("[ ]", "[x]"))
        self.assertEqual(rev, revision(self.change))
        self.assertFalse(advance("verify", "B1")["evidence_complete"])
        write(
            self.change / "acceptance/results.json",
            json.dumps(
                {
                    "revision": rev,
                    "build": "B1",
                    "checks": [{"id": "retry", "status": "pass", "proof": "run-2"}],
                }
            ),
        )
        advance("verify")
        advance("verify", "B2")
        self.assertTrue(advance("finish", "B1")["evidence_complete"])
        write(
            self.spec, self.spec.read_text().replace("one record", "one unique record")
        )
        advance("review", "B1")

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_mvp_first_parallel_and_handoff(self):
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        write(self.change / ".openspec.yaml", "schema: spydell\n")
        write(
            self.change / "acceptance/qa-plan.md",
            "QA неприменим — фоновая операция без интерфейса.",
        )
        write(
            self.change / "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n| Retry | Duplicate | retry | 2.4 |\n",
        )
        plan = """# Tasks
Цель проекта: Сохранить запись без потерь.
Главный эпик: E2

## Инициатива I1 — Отчёты
### Эпик E1 — Видеть статистику
MVP: 1.1
#### Задача A — Счётчик
- [ ] 1.1 Считать повторы. Зависит от — нет. Области: [stats]
- [ ] 1.2 Выделить ключ. Зависит от — нет. Области: [keys]

## Инициатива I2 — Надёжное хранение
### Эпик E2 — Восстановление без дублей
MVP: 2.4
#### Задача B — Доставка
- [ ] 2.0 Добавить экспорт. Зависит от — нет. Области: [extras]
- [ ] 2.1 Сохранить запись. Зависит от — нет. Области: [storage]
- [ ] 2.2 Защитить повтор. Зависит от — нет. Области: [storage/keys]
#### Задача C — Восстановление
- [ ] 2.4 После обрыва видна ровно одна запись. Зависит от 1.2, 2.1, 2.2. Области: [storage]
"""
        write(self.tasks, plan)
        rev = revision(self.change)
        review = self.change / "acceptance/spec-review.md"
        approved = f"Независимое ревью: готово\nПроверенная редакция: {rev}\n"
        write(review, approved)

        def run(op="next", **args):
            return Reader(self.project).call(
                "execute", {"operation": op, "change": "records", **args}
            )

        r = run()
        self.assertEqual(r["batch"], ["1.2", "2.1"])
        self.assertIn("2.2", r["waiting"])
        self.assertEqual(r["deferred"], ["1.1", "2.0"])
        self.assertEqual(r["focus"]["target"], "2.4")
        self.assertEqual(set(r["checkpoints"]), set(r["batch"]))
        self.assertEqual(run("handoff", task="1.2")["focus"]["path"][1]["id"], "E1")
        self.assertFalse(run("action", task="2.0", action="implement")["candidates"])
        for task in ("1.2", "2.1"):
            plan = plan.replace(f"[ ] {task}", f"[x] {task}")
        write(self.tasks, plan)
        self.assertEqual(run()["batch"], ["2.2"])
        plan = plan.replace("[ ] 2.2", "[x] 2.2")
        write(self.tasks, plan)
        self.assertEqual(run()["step"], "blocked")
        write(
            review,
            approved
            + "".join(f"Проверено {n}: {rev} proof\n" for n in ("1.2", "2.1", "2.2")),
        )
        self.assertEqual(run()["batch"], ["2.4"])
        write(self.tasks, plan.replace("[ ] 2.4", "[x] 2.4"))
        self.assertEqual(run(build="B1")["step"], "verify")
        write(
            self.change / "acceptance/results.json",
            json.dumps(
                {
                    "revision": rev,
                    "build": "B1",
                    "checks": [{"id": "retry", "status": "pass", "proof": "run-2"}],
                }
            ),
        )
        self.assertEqual(run(build="B2")["step"], "verify")
        self.assertEqual(run(build="B1")["batch"], ["2.0"])
        self.assertEqual(
            run("action", task="2.0", action="implement", build="B1")["candidates"],
            ["2.0"],
        )
        self.assertEqual(run("dependencies")["tree"]["paths"]["2.1"], ["I2", "E2", "B"])
        write(self.tasks, plan.replace("MVP: 2.4", "MVP: 1.1"))
        self.assertEqual(run()["step"], "blocked")

    def test_shared_contract_folder_and_unknown_scope(self):
        from spydell.focus import batch

        tasks = [
            {"description": f"{n} work. Области: [{area}]"}
            for n, area in [
                (1, "api,contract:save"),
                (2, "client,contract:save"),
                (3, "ui"),
                (4, "API/subdir"),
                (5, "../outside"),
            ]
        ]
        selected, waiting = batch(tasks, ["1", "2", "3", "4", "5"])
        self.assertEqual(selected, ["1", "3"])
        self.assertEqual(set(waiting), {"2", "4", "5"})
