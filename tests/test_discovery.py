"""Plan preparation from existing project documents and ordinary OpenSpec tasks."""

import shutil
import unittest
from types import SimpleNamespace

from spydell.artifacts import markdown
from spydell.core import Reader
from spydell.discovery import draft, task_draft
from spydell.priorities import priorities
from spydell.resource_editor import _tasks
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
        self.assertIn("Project goal: ?", d["markdown"])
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
        self.assertIn("1.3 Третий. Depends on none.", text)
        self.assertEqual(q["task_draft"]["unconfirmed"], ["1.2", "1.3"])
        self.assertFalse(q.get("candidates"))
        write(self.tasks, text.replace("MVP: ?", "MVP: 1.2"))
        self.assertNotIn("task_draft", query(change="records"))
        self.assertRaises(ValueError, markdown, query())

    def test_legacy_task_fields_are_normalized_only_in_the_draft(self):
        source = ("Требует архив: base\n## 1. Запись\n"
                  "- [ ] 1.1 Текст. Зависит от — нет. Области: [app] [профили: user]\n"
                  "  - blocked-by: нет\n"
                  "- [ ] 1.2 Проверка. Depends on 1.1.\n")
        write(self.tasks, source)
        state = SimpleNamespace(directory=self.change, apply={"tasks": _tasks(self.tasks)})
        selected = {"epics": {"records/main": {"initiative_id": "I", "epic": "main"}}, "goal": "Ship."}
        markdown = task_draft(state, selected)["markdown"]
        self.assertIn("Requires archive: base", markdown)
        self.assertIn("1.1 Текст. Depends on none. Areas: [app] [profiles: user]", markdown)
        self.assertIn("  - blocked-by: none", markdown)
        self.assertEqual(markdown.count("Depends on"), 2)
        self.assertEqual(self.tasks.read_text(), source)

    def test_missing_declared_map_never_reassigns_owner(self):
        write(
            self.change / "proposal.md",
            "- Инициатива [карта](../../../docs/.spydell/primary/map.md)\n",
        )
        d = draft(self.root, ["records"], {})
        item = d["changes"]["records"]
        self.assertIn("| ? | records/main |", d["markdown"])
        self.assertIn("primary", item["declared"])
        self.assertIn("storage", item["initiatives"])
        self.assertIn("primary", d["markdown"])
        self.assertIn("proposal.md:1", d["markdown"])
        self.assertTrue(item["issues"])

    def test_duplicate_epic_preserves_all_sources_and_requires_decision(self):
        write(
            self.tasks,
            "## Инициатива I1 — Альфа\n### Эпик E — Один\nMVP: 1.1\n"
            "## Инициатива I2 — Бета\n### Эпик E — Два\nMVP: 2.1\n"
            "### Эпик F — Два\nMVP: 2.2\n",
        )
        d = draft(self.root, ["records"], {})
        item = d["changes"]["records"]
        self.assertIn("| ? | records/E |", d["markdown"])
        self.assertIn("| I2 | records/F |", d["markdown"])
        self.assertNotIn("E", item["epics"])
        self.assertEqual([x["mvp"] for x in item["conflicts"]["E"]], ["1.1", "2.1"])
        for value in ("I1", "I2", "tasks.md:2", "tasks.md:5"):
            self.assertIn(value, d["markdown"])
        self.assertTrue(item["issues"])

    def test_roadmap_does_not_replace_missing_linked_map(self):
        write(self.root / "docs/.spydell/primary/roadmap.md", "# План\n")
        write(
            self.change / "proposal.md",
            "Инициатива: [карта](docs/.spydell/primary/map.md)\n",
        )
        d = draft(self.root, ["records"], {})
        self.assertIn("| ? | records/main |", d["markdown"])
        self.assertIn("primary", d["markdown"])

    def test_incidental_reference_to_absent_owner_is_not_a_candidate(self):
        write(self.map, "# Хранилище\n")
        write(self.change / "proposal.md", "Связано с docs/.spydell/foo/.\n")
        d = draft(self.root, ["records"], {})
        self.assertIn("| ? | records/main |", d["markdown"])
        self.assertFalse(d["changes"]["records"]["initiatives"])

    def test_repeated_mvp_cannot_silently_change_target(self):
        write(
            self.tasks,
            "## Инициатива I — Альфа\n### Эпик E — Один\nMVP: 1.1\nMVP: 2.1\n",
        )
        d = draft(self.root, ["records"], {})
        info = d["changes"]["records"]["epics"]["E"]
        self.assertNotIn("mvp", info)
        self.assertEqual(
            info["mvp_conflict"], {"tasks.md:3": "1.1", "tasks.md:4": "2.1"}
        )
        self.assertIn("Повтор MVP", d["markdown"])

    def test_allowed_paths_are_advisory_and_malformed_scopes_stay_unknown(self):
        from spydell.discovery import task_draft
        from spydell.state import Snapshot

        descriptions = [
            "1.1 Первый (allowed-paths: `internal/api/`, testdata/)",
            "1.2 Второй (allowed-paths: всё в репозитории)",
            "1.3 Третий (allowed-paths: ../elsewhere)",
            "1.4 Общий (allowed-paths: src/). Области: [env:mac]",
            "1.5 Неясно (allowed-paths: files/, *)",
        ]
        write(self.tasks, "".join(f"- [ ] {text}\n" for text in descriptions))
        tasks = [
            {
                "sourcePath": str(self.tasks),
                "line": i,
                "done": False,
                "description": text,
            }
            for i, text in enumerate(descriptions, 1)
        ]
        state = Snapshot(self.change, "spydell", {}, {"tasks": tasks}, True)
        draft = task_draft(
            state,
            {
                "epics": {"main": {"initiative_id": "I", "epic": "main"}},
                "goal": "Запись",
            },
        )
        self.assertIn("Areas: [internal/api, testdata]", draft["markdown"])
        self.assertIn("Areas: [env:mac]", draft["markdown"])
        self.assertEqual(draft["markdown"].count("Areas:"), 2)
        self.assertEqual(len(draft["unconfirmed"]), 5)
