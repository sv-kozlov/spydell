"""One project, two packages, three initiatives and several independent MVPs."""

import json
import shutil
import unittest
from unittest.mock import patch

from spydell import dashboard_tasks, focus, graph
from spydell.constraints import archives, hold
from spydell.core import Reader, validate
from spydell.priorities import priorities
from spydell.readiness import revision
from spydell.resource_editor import _tasks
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
        done = self.query()
        self.assertEqual(done["step"], "finish")
        self.assertEqual(done["change"], "records")
        self.assertEqual(list(done["completion"]), ["records", "base"])
        self.assertTrue(all(v["step"] == "finish" for v in done["completion"].values()))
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
        product = self.root / "docs/product-map.md"
        write(product, "Project goal: Different outcome")
        with self.assertRaisesRegex(StateError, "Расходятся цели"):
            self.query()
        write(product, GOAL.replace("Цель проекта:", "Project goal:"))
        self.plan.unlink()
        self.assertEqual(self.query()["unranked"], ["base", "records"])
        self.assertEqual(self.query(change="records")["batch"], ["1.1"])
        write(self.plan, PLAN.replace("base/save |\n", "other/save |\n"))
        with self.assertRaisesRegex(StateError, "other/save"):
            self.query()
        product.unlink()
        write(self.plan, PLAN.replace(GOAL, "Цель проекта: Иная"))
        with self.assertRaisesRegex(StateError, "цель"):
            self.query()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_assignment_shares_one_analysis_per_package(self):
        from collections import Counter
        from spydell import constraints, graph, project_guidance, readiness, trace

        reader = Reader(self.project)
        opts = dict(change="base", task="1.1", action="implement", profiles=["system"],
                    goal="Записать", build="B1")
        for operation in ("context", "handoff", "write"):
            with (
                self.subTest(operation=operation),
                patch.object(readiness, "analyze", wraps=graph.analyze) as analyze,
                patch.object(graph, "analyze", analyze),
                patch.object(readiness, "revision", wraps=readiness.revision) as revision_call,
                patch.object(trace, "_rows", wraps=trace._rows) as rows,
                patch.object(constraints, "group_headers", wraps=constraints.group_headers) as headers,
                patch.object(project_guidance, "collect", wraps=project_guidance.collect) as guidance,
            ):
                if operation == "write":
                    view, guard = reader.prepare_write(dict(opts, operation="handoff"))
                    self.assertEqual(view, handoff)
                    guard()
                else:
                    view = reader.call("execute", dict(opts, operation=operation))
                    if operation == "handoff":
                        handoff = view
                self.assertIn("1.1", view["candidates"])
                self.assertEqual(view["focus"]["epic"], "save")
                self.assertFalse(view["authorized"])
                self.assertEqual(guidance.call_count, 1)
                expected = Counter([self.change, self.base])
                self.assertEqual(Counter(c.kwargs["directory"] for c in analyze.call_args_list), expected)
                self.assertEqual(Counter(c.args[0] for c in headers.call_args_list), expected)
                self.assertEqual(Counter(c.args[0] for c in revision_call.call_args_list), expected)
                self.assertEqual(Counter(c.args[0].parents[1] for c in rows.call_args_list
                                         if c.args[0].name == "spec-matrix.md"), expected)

        write(self.change / "tasks.md", RECORDS + "\n")
        with self.assertRaises(StateError):
            guard()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_reuse_report_rows_but_recheck_build_and_full_evidence(self):
        from spydell import trace

        self.complete(self.base, "1.1", "2.1")
        reader = Reader(self.project)
        opts = dict(operation="context", change="base", task="1.1", build="B1")
        with patch.object(trace, "_structured", wraps=trace._structured) as parse:
            current = reader.call("execute", opts)
            self.assertTrue(current["current"])
            self.assertEqual(current["observations"]["retry"]["status"], "passed")
            self.assertEqual(parse.call_count, 1)
            other = reader.call("execute", dict(opts, build="B2"))
            self.assertFalse(other["current"])
            self.assertNotIn("observations", other)
            self.assertEqual(parse.call_count, 2)

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_assignment_keeps_checks_outside_selected_task(self):
        reader = Reader(self.project)
        opts = dict(operation="handoff", change="base", task="1.1", action="implement",
                    profiles=["system"], goal="Записать", build="B1", session="s", recipient="r")
        before = reader.call("execute", opts)
        self.assertIn("1.1", before["candidates"])
        matrix = self.base / "acceptance/spec-matrix.md"
        write(matrix, matrix.read_text() + "| Missing | Another | other | 1.2 |\n")
        after = reader.call("execute", dict(opts, previous=before["version"]))
        self.assertFalse(after["complete"])
        self.assertFalse(after["candidates"])
        self.assertEqual(after["mode"], "full")
        self.assertNotEqual(before["version"], after["version"])
        with self.assertRaisesRegex(ValueError, "Нет допуска"):
            reader.prepare_write(opts)

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_shared_catalog_expires_after_one_request(self):
        from collections import Counter

        calls = Counter()
        original = Project._json

        def count(project, *args):
            calls[args[0]] += 1
            return original(project, *args)

        reader = Reader(self.project)
        with patch.object(Project, "_json", count):
            for _ in range(2):
                calls.clear()
                result = reader.call("execute", {"operation": "next", "build": "B1"})
                self.assertEqual(result["step"], "implement")
                self.assertEqual(calls, dict(context=1, list=1, status=2, instructions=2, validate=2))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_changes_during_read(self):
        read = self.project.read

        def drift(name, **options):
            state = read(name, **options)
            if name == "records":
                write(self.base / "tasks.md", BASE + "\n")
            return state

        with (
            patch.object(Project, "read", side_effect=drift),
            self.assertRaisesRegex(StateError, "изменились"),
        ):
            self.query()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_prepare_one_package_while_another_can_progress(self):
        (self.base / "tasks.md").unlink()
        qa = self.base / "acceptance/qa-plan.md"
        body = qa.read_text()
        qa.unlink()
        r = self.query()
        self.assertEqual(
            (r["step"], r["change"], r["artifact"]), ("spec", "base", "qa-plan")
        )
        self.assertEqual(r["batch"], ["records:2.1"])
        self.assertEqual(r["epics"]["records/open"]["waiting_for"], ["base/save"])
        self.assertEqual(self.query(change="base")["step"], "spec")
        write(qa, body)
        self.assertEqual(self.query()["step"], "tasks")
        write(self.base / "tasks.md", BASE)
        self.assertEqual(self.query()["batch"], ["base:1.1", "base:2.1"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_project_finish_needs_current_dependency(self):
        self.complete(self.change, "1.1", "1.2", "2.1", "2.2")
        self.complete(self.base, "1.1", "1.2", "2.1")
        results = self.base / "acceptance/results.json"
        data = json.loads(results.read_text())
        data["build"] = "old"
        write(results, json.dumps(data))
        self.assertEqual(self.query(change="records")["step"], "blocked")
        gate = self.query("action", change="records", action="finish")
        self.assertFalse(gate["evidence_complete"])
        self.assertIn("base/save", str(gate["issues"]))
        data["build"] = "B1"
        write(results, json.dumps(data))
        self.assertTrue(
            self.query("action", change="records", action="finish")["evidence_complete"]
        )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_finish_requires_checks_outside_the_mvp(self):
        matrix = self.base / "acceptance/spec-matrix.md"
        write(matrix, matrix.read_text() + "| Retry | Duplicate | hint | 1.2 |\n")
        self.approve(self.base)
        self.complete(self.change, "1.1", "1.2", "2.1", "2.2")
        self.complete(self.base, "1.1", "1.2", "2.1")
        r = self.query()
        self.assertEqual(r["step"], "verify")
        self.assertEqual(r["change"], "base")
        self.assertIn("hint", str(r["completion"]["base"]["evidence_issues"]))
        self.assertEqual(r["completion"]["records"]["step"], "finish")

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_archive_waits_for_release_not_just_mvp(self):
        write(self.tasks, "Требует архив: base\n" + RECORDS)
        self.approve(self.change)
        write(
            self.base / "tasks.md", BASE.replace("MVP: 1.1", "MVP: 1.1\nПриёмка: 1.2")
        )
        self.approve(self.base)
        self.complete(self.base, "1.1", "2.1")
        q = self.query()
        self.assertEqual(q["batch"], ["base:1.2"])
        self.assertIn("archive:base", q["waiting"]["records:1.1"])
        self.assertEqual(q["epics"]["base/save"]["effective_priority"], [1, 1])
        self.assertEqual(q["epics"]["base/save"]["unlocks"], "records/open")
        self.assertFalse(
            self.query("action", action="implement", change="records", task="1.1")[
                "candidates"
            ]
        )
        self.complete(self.base, "1.2")
        self.assertEqual(self.query()["step"], "finish")
        write(
            self.plan,
            "\n".join(
                line.replace(" | base/save |", " | — |")
                for line in PLAN.splitlines()
                if not line.startswith(("| I2", "| I3"))
            )
            + "\n",
        )
        archive = self.base.parent / "archive/2026-01-02-base"
        archive.parent.mkdir()
        self.base.rename(archive)
        self.assertIn("records:1.1", self.query()["batch"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_task_edge_requires_current_proof_and_only_blocks_one_branch(self):
        write(self.plan, PLAN.replace("1.1 | base/save", "1.1 | —"))
        write(
            self.tasks, RECORDS.replace("Прочитать", "(blocked-by: base:1.2) Прочитать")
        )
        self.approve(self.change)
        self.complete(self.base, "1.1", "2.1")
        q = self.query()
        self.assertEqual(q["batch"], ["base:1.2", "records:2.1"])
        self.assertIn("proof:base:1.2", q["waiting"]["records:1.1"])
        self.complete(self.base, "1.2")
        self.assertIn("records:1.1", self.query()["batch"])
        q = self.query(build="B2")
        self.assertNotIn("records:1.1", q["batch"])
        self.assertIn("records:2.1", q["batch"])
        self.assertFalse(
            self.query(
                "action", action="implement", change="records", task="1.1", build="B2"
            )["candidates"]
        )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_paused_and_superseded_work_with_and_without_table(self):
        write(self.plan, PLAN + "\nПауза: base — решение R1\n")
        self.assertEqual(self.query()["batch"], ["records:2.1"])
        self.assertEqual(self.query(change="base")["step"], "blocked")
        proposal = self.change / "proposal.md"
        write(
            proposal,
            "> **Заменён** change [`base`](../base/proposal.md)\n"
            + proposal.read_text(),
        )
        self.approve(self.change)
        q = self.query()
        self.assertFalse(q["batch"])
        self.assertEqual(q["decision"]["agent"], "spydell")
        self.plan.unlink()
        self.assertEqual(self.query(change="records")["step"], "blocked")

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_unrelated_broken_plan_and_external_stand(self):
        write(self.base / "tasks.md", "- [ ] Список без номеров\n")
        self.approve(self.base)
        self.assertEqual(self.query()["batch"], ["records:2.1"])
        write(
            self.tasks,
            RECORDS.replace("Найти запись.", "(blocked-by: P2) Найти запись."),
        )
        self.approve(self.change)
        q = self.query()
        self.assertFalse(q["batch"])
        self.assertIn("P2", str(q["epics"]["records/find"]["blockers"]))

    def test_english_tree_and_dashboard_share_the_same_path(self):
        write(
            self.tasks,
            "Project goal: Ship.\nMain epic: open\n## Initiative I1 — Data\n"
            "### Epic open — Open\nMVP: 1.1\nAcceptance: 1.2\n#### Task A — Open\n"
            "- [ ] 1.1 Visible. Depends on none. Areas: [app]\n"
            "- [ ] 1.2 Check. Depends on 1.1.\n",
        )
        tasks = _tasks(self.tasks)
        analysis = graph.analyze(tasks, directory=self.change)
        tree = focus.hierarchy(self.change, tasks, analysis, "", None)
        self.assertEqual(tree["acceptance"], ["1.2"])
        self.assertEqual(tree["paths"]["1.1"], ["I1", "open", "A"])
        item = dashboard_tasks.tasks(self.root, self.change)["items"][0]
        self.assertTrue(item["path"][1]["main"])
        self.assertEqual(item["path"][1]["acceptance"], "1.2")
        write(self.tasks, "Главный эпик: open\n" + self.tasks.read_text())
        with self.assertRaisesRegex(ValueError, "Повтор"):
            focus.hierarchy(self.change, _tasks(self.tasks), analysis, "", None)

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_english_queue_for_legacy_changes(self):
        write(
            self.plan,
            "Project goal: Открыть запись после сбоя.\nPause: base — Waiting\n"
            "| Initiative | Epic | Priority | Requires MVP |\n|---|---|---|---|\n"
            "| I1 | records/open | 1.1 | — |\n| I2 | base/save | 2.1 | — |\n",
        )
        queue = self.query()
        self.assertEqual(queue["batch"], ["records:1.1"])
        self.assertIn("Waiting", queue["holds"]["base"])

    def test_duplicate_legacy_and_english_priority_headers_are_ambiguous(self):
        write(
            self.plan,
            "Project goal: Ship.\n| Initiative | Epic | Эпик | Priority | Requires MVP |\n"
            "|---|---|---|---|---|\n| I1 | records/open | base/save | 1.1 | — |\n",
        )
        with self.assertRaises(StateError):
            priorities(self.plan)

    def test_english_holds_and_archive_conditions(self):
        path = self.change / "proposal.md"
        for value in ("Status: paused", "Status: frozen", "Status: canceled", "Superseded by change base"):
            write(path, "> **" + value + "**\n")
            self.assertIn(value, hold(self.change))
        write(path, "Provisional: tasks wait for archive W1\n## Predecessor Outcomes\n| W1 `base` | archive |\n")
        write(self.tasks, "Requires archive: other\nProvisional: tasks wait for archive `third`\n")
        self.assertEqual(archives(self.change), ["base", "other", "third"])

    def test_archive_survives_rewritten_tasks_and_ambiguous_names(self):
        path = self.change / "proposal.md"
        text = "- **Предварительный**: задачи не начинаются до архива W1 и своих предпосылок.\n## Predecessor Outcomes\n| W1 `base` | архив |\n"
        write(path, text)
        self.assertEqual(archives(self.change), ["base"])
        write(path, text + "| W1 `other` | архив |\n")
        self.assertEqual(archives(self.change), ["уточнить W1"])
        write(path, "```\n" + text + "```\n")
        self.assertFalse(archives(self.change))

    def single_plan(self):
        write(
            self.plan,
            GOAL
            + "\n\n| Инициатива | Эпик | Приоритет | Требует MVP |\n|---|---|---|---|\n| I | records/main | 1.1 | — |\n",
        )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_numeric_blocker_survives_migration_and_beats_file_order(self):
        self.single_plan()
        for heading, inline in [(" (blocked-by: 2.1)", ""), ("", " (blocked-by: 2.1)")]:
            with self.subTest(heading=heading):
                write(
                    self.tasks,
                    f"## 1. Окно{heading}\n- [ ] 1.1 Открыть запись{inline}.\n## 2. Данные\n- [ ] 2.1 Получить запись.\n",
                )
                self.approve(self.change)
                text = self.query(change="records")["task_draft"]["markdown"]
                self.assertIn("Depends on 2.1.", text)
                self.assertIn("Получить запись. Depends on none.", text)
                write(self.tasks, text.replace("MVP: ?", "MVP: 1.1"))
                self.approve(self.change)
                self.assertEqual(self.query()["batch"], ["records:2.1"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_conflicting_group_and_inline_blockers_do_not_produce_draft(self):
        self.single_plan()
        write(
            self.tasks,
            "## 1. Окно (blocked-by: 2.1)\n- [ ] 1.1 Открыть запись.\n## 2. Данные\n- [ ] 2.1 Получить запись (blocked-by: 1.1).\n",
        )
        self.approve(self.change)
        q = self.query(change="records")
        self.assertNotIn("task_draft", q)
        self.assertIn("Цикл", " ".join(q["issues"]))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_unparenthesized_blocker_does_not_absorb_appended_field(self):
        self.single_plan()
        write(
            self.tasks,
            "## Запись\n- [ ] 1.1 Открыть. blocked-by: 2.1\n- [ ] 2.1 Получить.\n",
        )
        self.approve(self.change)
        text = self.query(change="records")["task_draft"]["markdown"]
        write(self.tasks, text.replace("MVP: ?", "MVP: 1.1"))
        self.approve(self.change)
        self.assertEqual(self.query()["batch"], ["records:2.1"])
        self.assertFalse(self.query("dependencies", change="records")["blockers"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_migrated_mvp_runs_disjoint_groups_without_waiting_for_stand(self):
        self.single_plan()
        write(
            self.tasks,
            """## 1. Основа
- [x] 1.1 Каркас.
- [ ] 1.2 Стенд (blocked-by: P2).
## 2. Протокол (allowed-paths: `internal/soap/`, `testdata/`; blocked-by: 1.1)
- [ ] 2.1 Ответ.
## 3. База (allowed-paths: testdata/schema/; blocked-by: 1.1)
- [ ] 3.1 Схема.
## 4. Файлы (allowed-paths: internal/upload/; blocked-by: 1.1)
- [ ] 4.1 Приём.
## 5. Расчёт (blocked-by: 1.1)
- [ ] 5.1 Очередь (allowed-paths: internal/calc/).
- [ ] 5.2 Проверка (blocked-by: P2).
## 6. Цель (blocked-by: 2, 3, 4, 5.1)
- [ ] 6.1 Запуск.
""",
        )
        self.approve(self.change)
        draft = self.query(change="records")["task_draft"]
        text = draft["markdown"]
        self.assertIn("Depends on 2.1, 3.1, 4.1, 5.1.", text)
        self.assertIn("Areas: [internal/upload]", text)
        write(self.tasks, text.replace("MVP: ?", "MVP: 6.1"))
        write(
            self.change / "acceptance/spec-matrix.md",
            "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n| Retry | Duplicate | retry | 1.1, 2.1, 3.1, 4.1, 5.1, 6.1 |\n",
        )
        self.approve(self.change)
        self.assertFalse(self.query()["batch"])
        rev = revision(self.change)
        write(
            self.change / "acceptance/spec-review.md",
            f"Независимое ревью: готово\nПроверенная редакция: {rev}\nПроверено 1.1: {rev} proof\n",
        )
        q = self.query()
        self.assertEqual(q["batch"], ["records:2.1", "records:4.1", "records:5.1"])
        self.assertIn("records:2.1", q["waiting"]["records:3.1"])
        self.assertIn("P2", str(q["epics"]["records/main"]["blockers"]["5.2"]))
        self.assertNotIn("6.1", q["epics"]["records/main"]["blockers"])
        self.assertEqual(self.query(change="records")["batch"], ["2.1", "4.1", "5.1"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_legacy_external_hold_is_local_and_no_target_is_chosen_implicitly(self):
        self.plan.unlink()
        write(
            self.tasks,
            """## 1. Каркас
- [x] 1.1 Основа.
- [ ] 1.2 Стенд (blocked-by: P2).
## 2. Протокол (blocked-by: 1.1)
- [ ] 2.1 Ответ.
## 3. Файлы (blocked-by: 1.1)
- [ ] 3.1 Приём.
## 4. Приёмка
- [ ] 4.1 Отчёт.
""",
        )
        rev = revision(self.change)
        write(
            self.change / "acceptance/spec-review.md",
            f"Независимое ревью: готово\nПроверенная редакция: {rev}\nПроверено 1.1: {rev} proof\n",
        )
        d = self.query("dependencies", change="records")
        self.assertEqual(d["unconfirmed"], ["4.1"])
        self.assertEqual(d["dependencies"]["2.1"], ["1.1"])
        self.assertEqual(d["candidates"], ["2.1", "3.1"])
        self.assertIn("P2", str(d["blockers"]["1.2"]))
        self.assertIn("4.1", d["blockers"])
        self.assertEqual(self.query(change="records")["step"], "focus")

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_completed_graph_does_not_freeze_remaining_plain_checklist(self):
        self.plan.unlink()
        write(
            self.tasks,
            """## 1. Завершённая часть
- [x] 1.1 Подготовка.
- [x] 1.2 Поставка (blocked-by: 1.1).
## 2. Остаток
- [ ] 2.1 Первая проверка.
- [ ] 2.2 Итог.
""",
        )
        self.approve(self.change)
        d = self.query("dependencies", change="records")
        self.assertEqual(d["dependencies"]["2.1"], [])
        self.assertEqual(d["unconfirmed"], ["2.1", "2.2"])
        self.assertEqual(d["candidates"], ["2.1"])
        self.assertIn("2.2", d["blockers"])
        self.assertFalse(
            self.query("action", change="records", action="implement", proposed="2.2")[
                "candidates"
            ]
        )
