"""Plan preparation from existing project documents and ordinary OpenSpec tasks."""

import shutil
import unittest

from spydell.artifacts import markdown
from spydell.core import Reader
from spydell.discovery import draft
from spydell.priorities import priorities
from spydell.state import StateError

if __package__:
    from .test_execution import Sandbox, write
else:
    from test_execution import Sandbox, write


class Draft(Sandbox):
    def setUp(self):
        super().setUp()
        self.plan = self.root / "openspec/priorities.md"
        self.map = self.root / "docs/.spydell/storage/map.md"
        write(
            self.map,
            "# Хранилище\n[план](../../../openspec/changes/records/proposal.md)\n",
        )
        write(self.root / "docs/product-map.md", "Цель проекта: Сохранить измерение.\n")
        write(self.root / "docs/PROGRESS.md", "Последняя волна на паузе.\n")
        write(
            self.tasks,
            "## Проверка\n- [x] 1.1 Первый.\n- [ ] 1.2 Второй.\n- [ ] 1.3 Третий.\n",
        )

    def test_conflicting_mentions_require_lead_but_direct_owner_wins(self):
        write(
            self.root / "docs/.spydell/app/roadmap.md",
            "## Порядок\nСначала openspec/changes/records/tasks.md\n",
        )
        proposal = self.change / "proposal.md"
        write(proposal, "## Predecessor Outcomes\nЗависим от архивной волны.\n")
        d = draft(self.root, ["records"], {})
        self.assertIn("| ? | records/main |", d["markdown"])
        r = d["changes"]["records"]
        self.assertEqual((r["total"], r["remaining"]), (3, 2))
        self.assertIn("Зависим", r["prerequisites"]["excerpt"])
        self.assertIn("app", d["roadmaps"])
        self.assertEqual(d["signals"][0]["source"], "docs/PROGRESS.md:1")
        write(proposal, "- Инициатива [карта](../../../docs/.spydell/storage/map.md)\n")
        self.assertIn(
            "| storage | records/main |", draft(self.root, ["records"], {})["markdown"]
        )
        self.assertNotIn(
            "records/main",
            draft(self.root, ["records"], {"records": "пауза"})["markdown"],
        )

    def test_tree_and_goal_conflict_are_carried_into_draft(self):
        write(
            self.tasks,
            "Цель проекта: Поиск.\n## Инициатива S — Хранилище\n### Эпик E — Поиск\nMVP: 1.2\n### Эпик F — Запись\nMVP: 1.3\n",
        )
        d = draft(self.root, ["records"], {})
        self.assertEqual(len(d["goals"]), 2)
        self.assertIn("Цель проекта: ?", d["markdown"])
        self.assertIn("| S | records/E |", d["markdown"])
        self.assertIn("| S | records/F |", d["markdown"])
        write(self.plan, d["markdown"])
        self.assertRaises(StateError, priorities, self.plan)

    def test_examples_do_not_create_links_and_symlinks_are_rejected(self):
        write(self.map, "~~~\nopenspec/changes/records/tasks.md\n~~~\n")
        self.assertFalse(
            draft(self.root, ["records"], {})["changes"]["records"]["initiatives"]
        )
        self.map.unlink()
        self.map.symlink_to(self.tasks)
        self.assertRaises(StateError, draft, self.root, ["records"], {})

    @unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
    def test_read_only_round_trip_with_two_deliberate_choices(self):
        def query(**args):
            before = self.snapshot()
            r = Reader(self.project).call("execute", {"operation": "next", **args})
            self.assertEqual(before, self.snapshot())
            self.assertFalse(r["authorized"])
            return r

        q = query()
        self.assertEqual(q["step"], "focus")
        self.assertEqual(q["batch"], [])
        write(self.plan, markdown(q).replace("| ? | ? |", "| 1.1 | — |"))
        q = query(change="records")
        text = markdown(q)
        self.assertIn("MVP: ?", text)
        self.assertIn("[x] 1.1 Первый.", text)
        self.assertIn("1.3 Третий. Зависит от 1.2.", text)
        self.assertFalse(q.get("candidates"))
        write(self.tasks, text.replace("MVP: ?", "MVP: 1.2"))
        self.assertNotIn("task_draft", query(change="records"))
        self.assertRaises(ValueError, markdown, query())
