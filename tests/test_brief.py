"""One read-only view over the unranked backlog."""

import re
import shlex
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import constraints, discovery
from spydell.cli import parser
from spydell.core import Reader, validate
from spydell.graph import analyze
from spydell.state import StateError

if __package__:
    from .test_execution import Sandbox, write
else:
    from test_execution import Sandbox, write


class Brief(Sandbox):
    def setUp(self):
        super().setUp()
        write(self.root / "docs/product-map.md", "Цель проекта: Выдать билет.\n")
        write(self.root / "docs/PROGRESS.md", "Скрыта выдача\nбилета при сбое.\n")
        write(
            self.tasks,
            "## 1. Каркас\n- [x] 1.1 Старт\n"
            "## 2. Сайт (repository: app; allowed-paths: ui/; blocked-by: 1.1)\n"
            "- [ ] 2.1 Тема\n- [ ] 2.2 Цвет\n- [ ] 2.3 Выдача билета\n"
            "## 3. Сервис (repository: app; allowed-paths: ui/api; blocked-by: 1.1)\n"
            "- [ ] 3.1 (blocked-by: P7) Проверка\n"
            "## 4. Иное (repository: lib; allowed-paths: ui/)\n- [ ] 4.1 Работа\n",
        )

    def query(self, goal="выдача билета"):
        return Reader(self.project).call(
            "execute", {"operation": "next", "brief": goal}
        )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_matched_task_reuses_verified_project_list(self):
        from spydell.state import Project

        with patch.object(Project, "catalog", wraps=self.project.catalog) as catalog:
            result = self.query()
        self.assertIn("2.3", result["brief"]["match"])
        catalog.assert_called_once_with()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_brief_preserves_intent_even_without_match(self):
        write(self.root / "docs/product-map.md", "Project goal: Ticket delivery.\n")
        brief = self.query("Unrelated objective")["brief"]
        self.assertEqual(brief["user_goal"], "Unrelated objective")
        self.assertEqual(brief["goals"], {"Ticket delivery.": ["docs/product-map.md:1"]})

    def test_only_project_next(self):
        validate("execute", {"operation": "next", "brief": "цель"})
        for extra in (
            {"change": "records"},
            {"operation": "dependencies", "change": "records"},
            {"brief": " "},
            {"brief": False},
        ):
            with self.assertRaises(ValueError):
                validate("execute", {"operation": "next", "brief": "цель", **extra})

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_product_and_outcome_survive_rewording_and_qa_details(self):
        other = self.change.parent / "desktop"
        shutil.copytree(self.change, other)
        write(other / "tasks.md", "- [ ] 8.3 Сборка для раздачи с сайта без входа на компьютере\n")
        write(self.root / "docs/.spydell/aurora-site/map.md", "# Aurora\n")
        write(self.change / "proposal.md", "См. docs/.spydell/aurora-site/map.md\n")
        write(
            self.tasks,
            "- [ ] 6.1 Шапка с навигацией и входом. Проверка: меню доступно клавиатурой.\n"
            "- [ ] 6.2 Страницы новостей и статей\n  - blocked-by: 6.1\n"
            "- [ ] 9.1 Проверить исходный код Aurora\n",
        )
        for goal in (
            "Посетитель сайта Aurora без входа находит новость или статью на компьютере",
            "Открыть статью или новость Aurora с доступной клавиатурной навигацией",
            "Новость или статья с доступной клавиатурной навигацией",
            "Гость Aurora читает статью на телефоне",
        ):
            with self.subTest(goal=goal):
                result = self.query(goal)
                self.assertIn("records/tasks.md:2 6.2", result["brief"]["match"])
                self.assertEqual(result["brief"]["dependencies"]["6.2"]["requires"], ["6.1"])
                self.assertEqual(result["batch"], [])
                self.assertFalse(result["authorized"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_scope_is_local_to_each_epic_and_initiative(self):
        write(self.tasks,
            "## Инициатива North — Север\n### Эпик Sell — Продажа\n"
            "- [ ] 1.1 Выдача билета\n"
            "## Инициатива South — Юг\n### Эпик Show — Просмотр\n"
            "- [ ] 2.1 Выдача билета\n### Эпик Pay — Оплата\n"
            "- [ ] 3.1 Выдача билета\n",
        )
        for goal, number in (("North выдача билета", "1.1"), ("South оплата билета", "3.1"),
                             ("просмотр билета", "2.1")):
            with self.subTest(goal=goal):
                brief = self.query(goal)["brief"]
                self.assertIn(number, brief["match"])
                self.assertNotIn("ties", brief)
        self.assertEqual(len(self.query()["brief"]["ties"]), 3)
        self.assertIsNone(self.query("South")["brief"]["match"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_declared_initiative_beats_incidental_cross_reference(self):
        for name in ("tickets", "mobile"):
            write(self.root / f"docs/.spydell/{name}/map.md", "# Project\n")
        other = self.change.parent / "other"
        shutil.copytree(self.change, other)
        write(other / "tasks.md", "- [ ] 1.1 Выдача билета онлайн\n")
        write(other / "proposal.md", "Инициатива docs/.spydell/mobile/map.md\nСм. docs/.spydell/tickets/map.md\n")
        write(self.change / "proposal.md", "Инициатива docs/.spydell/tickets/map.md\n")
        self.assertIn("records/", self.query("tickets выдача билета онлайн")["brief"]["match"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_unnumbered_row_keeps_match_but_never_unlocks_work(self):
        write(self.tasks, "- [ ] Без номера\n- [ ] 2.3 Выдача билета\n")
        result = self.query()
        self.assertIn("2.3 Выдача", result["brief"]["match"])
        self.assertIn(
            "tasks.md:1", str(result["brief"]["changes"]["records"]["issues"])
        )
        self.assertFalse(result["authorized"])
        self.assertEqual(result["batch"], [])
        state = self.project.read("records")
        self.assertFalse(analyze(state.apply["tasks"], directory=self.change)["ready"])
        for invalid in (
            "2.3 Дубль",
            "3.1 Цикл (blocked-by: 3.1)",
            "3.1 Нет (blocked-by: 9.9)",
        ):
            write(
                self.tasks,
                f"- [ ] Без номера\n- [ ] 2.3 Выдача билета\n- [ ] {invalid}\n",
            )
            self.assertIsNone(self.query()["brief"]["match"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_nested_constraints_survive_native_apply_and_stay_scoped(self):
        write(
            self.tasks,
            "- [ ] 1.1 Первый\n"
            "- [ ] 1.2 Второй\n  - repository: `site`; blocked-by: 1.1, P7; allowed-paths: `ui/`\n"
            "- [ ] 2.1 Выдача билета\n  - blocked-by: 1.1, 1.2\n  - blocked-by: base:3.1\n"
            "  - repository: `site`; allowed-paths: `ui/page`\n"
            "- [ ] 3.1 Независимо\n- blocked-by: 2.1\n"
            "~~~\n  - blocked-by: 8.8\n~~~\n",
        )
        tasks = self.project.read("records").apply["tasks"]
        self.assertEqual(tasks[1]["description"], "1.2 Второй")
        graph = analyze(tasks, directory=self.change)
        self.assertEqual(graph["blocked"], {"1.2": ["1.1"], "2.1": ["1.1", "1.2"]})
        self.assertEqual(graph["unconfirmed"], ["1.1", "3.1"])
        self.assertEqual(
            constraints.requirements(self.change, tasks),
            ({"2.1": ["base:3.1"]}, {"1.2": ["P7"]}),
        )
        brief = self.query()["brief"]
        self.assertIn("ui/page", str(brief["overlaps"]))
        self.assertEqual(brief["dependencies"]["2.1"]["requires"], ["1.1", "1.2"])
        self.assertIn("base:3.1", str(brief["dependencies"]["2.1"]))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_mvp_split_needs_two_scenarios_and_preserves_recorded_edge(self):
        write(
            self.tasks,
            "- [x] 1.1 Основа\n"
            "- [ ] 2.1 Публичный шаблон\n  - blocked-by: 1.1\n"
            "- [ ] 3.1 Кабинет\n  - blocked-by: 2.1\n"
            "- [ ] 4.1 Публичное меню и вход\n  - blocked-by: 3.1\n"
            "- [ ] 4.2 Выдача билета\n  - blocked-by: 4.1\n"
            "- [ ] Не разобрано\n",
        )
        matrix = self.change / "acceptance/spec-matrix.md"
        row = (
            "| Requirement | Scenario | Задачи |\n|---|---|---|\n"
            "| Публичный раздел | Выдача билета | 2.1, 4.1–4.2 |\n"
        )
        write(matrix, row + "| Переход | Вход из меню | 3.1, 4.1 |\n")
        before = self.snapshot()
        result = self.query("публичная выдача")
        brief = result["brief"]
        self.assertIn("4.2 Выдача", brief["match"])
        self.assertEqual(brief["dependencies"]["4.1"]["requires"], ["3.1"])
        self.assertTrue(brief["dependencies"]["1.1"]["done"])
        split = brief["split_review"]
        self.assertEqual(
            (split["task"], split["after"], split["retain"]), ("4.1", "2.1", "3.1")
        )
        self.assertIn("Вход из меню", str(split))
        self.assertIn("spec-matrix.md:3", str(split))
        self.assertIn("До согласования действуют исходные связи", split["proposal"])
        self.assertIn("не задерживает независимые проверки", split["proposal"])
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(result["authorized"])
        self.assertFalse(result["batch"])
        original = self.tasks.read_text()
        for condition in ("3.1, P7", "3.1, 2.1"):
            write(
                self.tasks,
                original.replace("blocked-by: 3.1", "blocked-by: " + condition),
            )
            self.assertNotIn("split_review", self.query("публичная выдача")["brief"])
        write(self.tasks, original)
        write(matrix, row)
        self.assertNotIn("split_review", self.query("публичная выдача")["brief"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_release_and_preview_are_separate_from_acceptance(self):
        write(
            self.root / "docs/.spydell/tickets/map.md",
            "# Касса\n[план](../../../openspec/changes/records/tasks.md)\n",
        )
        write(
            self.root / "docs/PROGRESS.md",
            "## Релиз\nСайт tickets опубликован.\n"
            "## Реализация preview\nОтдельная сборка openspec/changes/records/tasks.md\n",
        )
        result = self.query()
        evidence = str(result["brief"]["evidence"])
        self.assertIn("docs/PROGRESS.md:1 [Релиз]", evidence)
        self.assertIn("docs/PROGRESS.md:3 [Реализация preview]", evidence)
        self.assertFalse(result["authorized"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_focus_outside_first_two_with_evidence_and_scopes(self):
        before = self.snapshot()
        result = self.query()
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(result["authorized"])
        self.assertEqual(result["batch"], [])
        self.assertNotIn("draft", result)
        brief = result["brief"]
        self.assertIn("2.3 Выдача", brief["match"])
        self.assertIn("Скрыта выдача", str(brief["evidence"]))
        self.assertIn("PROGRESS.md:1", str(brief["evidence"]))
        self.assertIn("P7", str(brief["changes"]["records"]))
        self.assertIn("ui/api", str(brief["overlaps"]))
        self.assertNotIn("4.", str(brief["overlaps"]))
        self.assertIn(
            "draft", Reader(self.project).call("execute", {"operation": "next"})
        )

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_unknown_goal_and_fenced_examples(self):
        write(self.tasks, "~~~\n- [ ] 1.1 Билет\n~~~\n- [ ] Открытая задача\n")
        brief = self.query()["brief"]
        self.assertIsNone(brief["match"])
        self.assertIn("tasks.md:4", str(brief["changes"]["records"]))
        self.assertIn("нет номера", str(brief["changes"]["records"]))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_decisions_dependencies_and_qa_keep_sources_without_authorizing(self):
        folder = self.root / "docs/.spydell/delivery"
        write(
            folder / "map.md", "Уточнение 2026-04-02: выдача билета теперь по коду.\n"
        )
        write(
            folder / "roadmap.md",
            "## Порядок\nСначала оплата.\n## Реальные зависимости\n"
            "| P1 → S2 | Стенд нужен для приёмки, код независим |\n"
            "~~~\n| Ошибочный пример |\n~~~\n<!-- Скрытый пример -->\n",
        )
        write(
            self.root / "docs/PROGRESS.md",
            "## 2026-04-01 — макет\nВыдача билета по почте.\n",
        )
        write(
            self.change / "acceptance/qa-plan.md",
            "## Приёмка\nВыдача билета\nна стенде\nпосле оплаты\nпроверена.\nНатурный прогон открыт.\n",
        )
        with patch("spydell.discovery._lines", wraps=discovery._lines) as read:
            result = self.query()
        for path in (
            folder / "roadmap.md",
            folder / "map.md",
            self.tasks,
            self.root / "docs/PROGRESS.md",
        ):
            self.assertEqual(
                sum(call.args == (path,) for call in read.call_args_list), 1
            )
        evidence = "\n".join(result["brief"]["evidence"])
        self.assertIn("docs/.spydell/delivery/map.md:1 Уточнение", evidence)
        self.assertIn("roadmap.md:1 Сначала оплата", evidence)
        self.assertIn(
            "roadmap.md:4 | P1 → S2 | Стенд нужен для приёмки, код независим", evidence
        )
        self.assertIn("docs/PROGRESS.md:2 [2026-04-01 — макет]", evidence)
        self.assertIn("openspec/changes/records/acceptance/qa-plan.md:2–6", evidence)
        self.assertIn("Натурный прогон открыт", evidence)
        self.assertNotIn("пример", evidence)
        self.assertFalse(result["authorized"])
        self.assertEqual(result["batch"], [])
        self.assertIn("2.3 Выдача", result["brief"]["match"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_dependency_excerpt_is_bounded_and_refreshed_per_call(self):
        path = self.root / "docs/.spydell/service/roadmap.md"
        write(
            path,
            "## Зависимости\n"
            + "".join(f"Строка {n}\n" for n in range(40))
            + "Выдача билета ждёт стенда.\n## Другое\nЗа пределами раздела\n",
        )
        first = self.query()["brief"]["evidence"]
        self.assertEqual(sum("roadmap.md:" in e for e in first), 16)
        self.assertIn("…", first)
        self.assertIn("ждёт стенда", str(first))
        self.assertNotIn("За пределами", str(first))
        write(path, "## Зависимости\nСтенд готов.\n")
        second = self.query()["brief"]["evidence"]
        self.assertNotIn("ждёт стенда", str(second))
        self.assertIn("Стенд готов", str(second))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_held_package_not_chosen(self):
        write(self.change / "proposal.md", "Статус: на паузе\n")
        result = self.query()
        self.assertIsNone(result["brief"]["match"])
        self.assertIn("на паузе", str(result["holds"]))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_linked_source_rejected(self):
        (self.change / "proposal.md").unlink()
        (self.change / "proposal.md").symlink_to(self.tasks)
        with self.assertRaises(StateError):
            self.query()

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_equal_matches_and_completed_work(self):
        write(
            self.tasks,
            "- [x] 1.1 Первый билет\n- [ ] 2.1 Выдача билета\n- [ ] 3.1 Выдача билета повторно\n",
        )
        brief = self.query()["brief"]
        self.assertEqual(len(brief["ties"]), 2)
        self.assertNotIn("1.1", str(brief["ties"]))
        self.assertEqual(brief["changes"]["records"]["unconfirmed"], ["2.1", "3.1"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_resource_question_includes_earlier_peer_but_not_blocked_or_done(self):
        write(
            self.tasks,
            "- [x] 1.1 Подготовка\n- [ ] 2.1 Второй стенд\n"
            "- [ ] 2.2 Выдача билета\n- [ ] 2.3 Печать (blocked-by: 2.2)\n",
        )
        result = self.query()
        review = result["brief"]["parallel_review"]
        self.assertEqual(review["change"], "records")
        self.assertEqual(review["task"], "2.2")
        self.assertEqual(review["compare"], ["2.1"])
        self.assertFalse(result["authorized"])
        self.assertEqual(result["batch"], [])
        write(
            self.tasks, "- [ ] 2.1 Стенд\n- [ ] 2.2 Выдача билета (blocked-by: 2.1)\n"
        )
        self.assertNotIn("parallel_review", self.query()["brief"])

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_archive_and_external_condition_survive(self):
        write(
            self.tasks,
            "Требует архив: base\n## 1. Сайт (blocked-by: P1)\n- [ ] 1.1 Выдача билета\n",
        )
        brief = self.query()["brief"]
        self.assertIsNone(brief["match"])
        self.assertEqual(brief["changes"]["records"]["archives"], ["base"])
        self.assertIn("P1", str(brief["changes"]["records"]["groups"]))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_cycle_is_not_a_match(self):
        write(
            self.tasks,
            "- [ ] 1.1 Выдача билета (blocked-by: 1.2)\n- [ ] 1.2 Оплата (blocked-by: 1.1)\n",
        )
        brief = self.query()["brief"]
        self.assertIsNone(brief["match"])
        self.assertIn("Цикл", str(brief["changes"]["records"]["issues"]))

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_approved_queue_not_replaced(self):
        write(
            self.root / "openspec/priorities.md",
            "Цель проекта: Выдать билет.\n\n| Инициатива | Эпик | Приоритет | Требует MVP |\n"
            "|---|---|---|---|\n| ticket | records/main | 1.1 | — |\n",
        )
        with self.assertRaisesRegex(ValueError, "Очередь уже задана"):
            self.query()


class PlanningRoute(unittest.TestCase):
    def test_execution_follows_plan_only_within_assignment(self):
        skills = Path(__file__).resolve().parents[1] / "skills"
        plan = (skills / "spydell-plan/SKILL.md").read_text()
        self.assertIn("For planning alone, finish with a reply without writing files", plan)
        route = plan.split("## From plan to result")[1]
        self.assertIn("within the authorized scope", route)
        self.assertIn("repeat the failed check", route)
        self.assertEqual(re.findall(r"\.\./spydell-(\w+)/SKILL.md", route),
                         ["qa", "implement", "verify"])
        self.assertIn("Continue available checks on the existing build", route)
        command = "spydell check action --action verify --change NAME"
        self.assertLess(route.index("repeat the failed check"), route.index(command))
        verification = (skills / "spydell-verify/SKILL.md").read_text()
        self.assertLess(verification.index("QA rules"), verification.index(command))
        for field in ("strict_valid", "evidence_complete", "progress"):
            self.assertIn(field, verification)
        implementation = (skills / "spydell-implement/SKILL.md").read_text()
        self.assertIn("execution.md#пробная-правка", implementation)
        self.assertIn("final_check", implementation)

    def test_fallback_keeps_the_same_criterion_and_unverified_result_open(self):
        skills = Path(__file__).resolve().parents[1] / "skills"
        for skill in ("plan", "implement", "verify"):
            text = (skills / f"spydell-{skill}/SKILL.md").read_text()
            self.assertIn("spydell-qa/SKILL.md#verify-a-scenario", text)
        qa = (skills / "spydell-qa/SKILL.md").read_text()
        rule = qa.split("## Verify a scenario")[1].split("## ")[0]
        for phrase in ("permitted method against the same criterion", "leave it open",
                       "alternative you tried", "specific prohibition",
                       "long article", "text bounds", "focus returns",
                       "anchor inside the article", "wait until visible",
                       "actual text column width", "table scrolling",
                       "Before closing the browser", "Tab and Enter", "Escape"):
            self.assertIn(phrase, rule)

    def test_combined_request_can_enter_through_implementation(self):
        skill = Path(__file__).resolve().parents[1] / "skills/spydell-implement/SKILL.md"
        entry = skill.read_text().split("## Task readiness")[0]
        self.assertIn("choice is still open", entry)
        self.assertIn("../spydell-plan/SKILL.md", entry)
        self.assertIn("spydell-qa/SKILL.md#verify-a-scenario", entry)

    def test_published_commands_select_the_three_read_only_branches(self):
        skill = Path(__file__).resolve().parents[1] / "skills/spydell-plan/SKILL.md"
        text = skill.read_text(encoding="utf-8")
        commands = re.findall(r"`(spydell check next[^`]*)`", text)
        seen = set()
        for command in commands:
            opts = vars(parser().parse_args(shlex.split(command)[1:]))
            args = {
                k: v for k, v in opts.items() if k in {"operation", "brief", "change"}
            }
            validate("execute", args)
            seen.add(tuple(sorted(args)))
        self.assertEqual(
            seen, {("brief", "operation"), ("operation",), ("change", "operation")}
        )
