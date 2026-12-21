"""One read-only view over the unranked backlog."""

import re
import shlex
import shutil
import unittest
from pathlib import Path

from spydell.cli import parser
from spydell.core import Reader, validate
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
