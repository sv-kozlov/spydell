"""One project, two packages, three initiatives and several independent MVPs."""

import json
import shutil
import unittest
from unittest.mock import patch

from spydell.core import Reader, validate
from spydell.readiness import revision
from spydell.state import Project, StateError

if __package__:
    from .test_execution import ROOT, Sandbox, write
else:
    from test_execution import ROOT, Sandbox, write

GOAL = "Цель проекта: Открыть запись после сбоя."
PLAN = f"""{GOAL}

| Инициатива | Эпик | Приоритет | Требует MVP |
|---|---|---|---|
| I1 | records/open | 1.1 | base/save |
| I1 | records/find | 1.2 | — |
| I2 | base/save | 3.1 | — |
| I3 | base/sync | 2.1 | — |
"""
RECORDS = f"""# Tasks
{GOAL}
Главный эпик: open

## Инициатива I1 — Доступ
### Эпик open — Открыть запись
MVP: 1.1
#### Задача A — Чтение
- [ ] 1.1 Прочитать запись. Зависит от — нет. Области: [view]
- [ ] 1.2 Изменить стиль. Зависит от — нет. Области: [theme]
### Эпик find — Найти запись
MVP: 2.1
#### Задача B — Поиск
- [ ] 2.1 Найти запись. Зависит от — нет. Области: [store/index]
- [ ] 2.2 Экспорт. Зависит от — нет. Области: [export]
"""
BASE = f"""# Tasks
{GOAL}
Главный эпик: sync

## Инициатива I2 — Данные
### Эпик save — Сохранить запись
MVP: 1.1
#### Задача A — Запись
- [ ] 1.1 Записать. Зависит от — нет. Области: [store]
- [ ] 1.2 Подсказка. Зависит от — нет. Области: [hint]
## Инициатива I3 — Сеть
### Эпик sync — Передать запись
MVP: 2.1
#### Задача B — Передача
- [ ] 2.1 Передать запись. Зависит от — нет. Области: [network]
"""


class ProjectQueue(Sandbox):
    def setUp(self):
        super().setUp()
        self.plan = self.root / "openspec/priorities.md"
        self.base = self.change.with_name("base")
        shutil.copytree(self.change, self.base)
        shutil.copytree(
            ROOT / "openspec/schemas/spydell", self.root / "openspec/schemas/spydell"
        )
        for d, tasks in [(self.change, RECORDS), (self.base, BASE)]:
            write(d / "tasks.md", tasks)
            write(d / ".openspec.yaml", "schema: spydell\n")
            write(
                d / "acceptance/qa-plan.md",
                "QA неприменим — фоновая операция без интерфейса.",
            )
            write(
                d / "acceptance/spec-matrix.md",
                "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n| Retry | Duplicate | retry | 1.1, 1.2, 2.1 |\n",
            )
            self.approve(d)
        write(self.plan, PLAN)

    def approve(self, d):
        write(
            d / "acceptance/spec-review.md",
            f"Независимое ревью: готово\nПроверенная редакция: {revision(d)}\n",
        )

    def complete(self, d, *numbers):
        tasks = d / "tasks.md"
        for n in numbers:
            write(tasks, tasks.read_text().replace(f"[ ] {n}", f"[x] {n}"))
        write(
            d / "acceptance/results.json",
            json.dumps(
                {
                    "revision": revision(d),
                    "build": "B1",
                    "checks": [{"id": "retry", "status": "pass", "proof": "run-5"}],
                }
            ),
        )

    def query(self, operation="next", build="B1", **kw):
        before = self.snapshot()
        args = {"operation": operation, **kw}
        if build:
            args["build"] = build
        response = Reader(self.project).call("execute", args)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(response["authorized"])
        return response

    def test_change_only_optional_for_next(self):
        for op in (
            "action",
            "readiness",
            "dependencies",
            "coverage",
            "context",
            "handoff",
            "incoming",
            "matrix",
            "report",
        ):
            with self.subTest(op=op), self.assertRaises(ValueError):
                validate("execute", {"operation": op})

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_project_cycle_and_local_gates(self):
        q = self.query()
        self.assertEqual(q["batch"], ["base:1.1", "base:2.1"], q)
        self.assertEqual(set(q["batch"]), set(q["checkpoints"]))
        self.assertEqual(q["epics"]["base/save"]["effective_priority"], [1, 1])
        self.assertEqual(q["epics"]["base/save"]["unlocks"], "records/open")
        self.assertIn("base/save", q["waiting"]["records:1.1"])
        self.assertIn("base:1.1", q["waiting"]["records:2.1"])
        self.assertEqual(self.query(change="base")["batch"], ["1.1", "2.1"])
        self.assertEqual(
            self.query("handoff", change="base", task="1.1")["focus"]["epic"], "save"
        )
        self.assertFalse(
            self.query("action", change="records", action="implement", proposed="1.1")[
                "candidates"
            ]
        )
        self.complete(self.base, "1.1", "2.1")
        self.assertEqual(self.query(build="B2")["batch"], ["records:2.1"])
        q = self.query()
        self.assertEqual(q["batch"], ["records:1.1", "records:2.1"])
        self.assertEqual(
            self.query("action", change="records", action="implement", task="2.1")[
                "candidates"
            ],
            ["2.1"],
        )
        self.assertEqual(self.query(change="base")["step"], "focus")
        self.complete(self.change, "1.1", "2.1")
        self.assertEqual(self.query(build=None)["step"], "verify")
        self.assertEqual(
            self.query()["batch"], ["records:1.2", "records:2.2", "base:1.2"]
        )

        self.complete(self.base, "1.2")
        self.complete(self.change, "1.2", "2.2")
        self.assertEqual(self.query()["step"], "focus")
        self.assertEqual(self.query(change="base")["step"], "finish")

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_local_prerequisite_crosses_epic_boundary(self):
        write(
            self.tasks,
            RECORDS.replace(
                "Найти запись. Зависит от — нет.", "Найти запись. Зависит от 1.2."
            ),
        )
        self.approve(self.change)
        q = self.query()
        self.assertNotIn("records:1.2", q["batch"])
        self.assertIn("base/save", q["waiting"]["records:1.2"])
        self.complete(self.base, "1.1")
        q = self.query()
        self.assertEqual(q["batch"], ["records:1.1", "records:1.2", "base:2.1"])
        self.assertEqual(q["targets"]["records:1.2"], "records/find")
        self.assertEqual(
            self.query("context", change="records", task="1.2")["focus"]["epic"], "find"
        )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_stale_transitive_prerequisite_and_cycle(self):
        self.complete(self.base, "1.1", "2.1")
        self.complete(self.change, "1.1")
        write(self.plan, PLAN.replace("1.2 | —", "1.2 | records/open"))
        write(self.base / "acceptance/results.json", "{}")
        q = self.query()
        self.assertEqual(q["batch"], [])
        self.assertEqual(q["step"], "verify")
        self.assertIn("base/save", q["epics"]["records/find"]["waiting_for"])
        write(self.plan, self.plan.read_text().replace("3.1 | —", "3.1 | records/find"))
        with self.assertRaisesRegex(StateError, "Цикл"):
            self.query()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_missing_priority_and_inconsistent_goal(self):
        self.plan.unlink()
        self.assertEqual(self.query()["unranked"], ["base", "records"])
        self.assertEqual(self.query(change="records")["batch"], ["1.1"])
        write(self.plan, PLAN.replace("base/save |\n", "other/save |\n"))
        with self.assertRaisesRegex(StateError, "other/save"):
            self.query()
        write(self.plan, PLAN.replace(GOAL, "Цель проекта: Иная"))
        with self.assertRaisesRegex(StateError, "цель"):
            self.query()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_changes_during_read(self):
        read = self.project.read

        def drift(name):
            state = read(name)
            if name == "records":
                write(self.base / "tasks.md", BASE + "\n")
            return state

        with (
            patch.object(Project, "read", side_effect=drift),
            self.assertRaisesRegex(StateError, "изменились"),
        ):
            self.query()
