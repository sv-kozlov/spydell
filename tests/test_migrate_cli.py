"""Migration must be opt-in, repeatable and limited to current planning documents."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from spydell import links, migrate
from spydell.state import Project, StateError


class MigrateCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = Project(self.root)
        self.tasks = self.write("openspec/changes/save/tasks.md",
            "- [x] 1.1 Первый. Зависит от — нет.\r\n- [ ] 1.2 Повтор. Depends on 1.1. Области: [src/view]\r\n")
        self.map = self.write("docs/.spydell/shop/map.md", "## Назначение\nЗаказы\n\n## Состояние\nВ работе\n")
        self.roadmap = self.write("docs/.spydell/shop/roadmap.md", "## Срезы\n### S1 — Сохранение\nВолна: 1\n")
        self.priorities = self.write("openspec/priorities.md",
            "Project goal: Заказы\n| Инициатива | Эпик | Приоритет | Требует MVP |\n"
            "|---|---|---|---|\n| I | save/first | 1.1 | — |\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def files(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def cli(self, *args):
        run = subprocess.run([sys.executable, "-m", "spydell", "--root", self.root, "migrate", "--json", *args],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_preview_apply_and_repeat(self):
        excluded = ["openspec/changes/archive/2026-01-01-save/tasks.md", "openspec/changes/save/acceptance.md",
                    "openspec/changes/save/acceptance/qa-plan.md", "docs/.spydell/archive/map.md",
                    "docs/.spydell/shop/waves/old/map.md", "docs/.spydell/shop/run-log.md",
                    "tests/fixtures/tasks.md", "docs/.spydell/shop/qa-report.md",
                    "docs/.spydell/reports/map.md", "openspec/changes/fixtures/tasks.md"]
        for name in excluded:
            self.write(name, "## Назначение\n- [ ] 1.1 Текст. Зависит от — нет.\n")
        original = self.files()
        preview = self.cli()
        self.assertEqual(original, self.files())
        self.assertEqual(preview["scanned"], 4)
        self.assertEqual(preview["recheck"], ["save"])
        self.assertIn("Depends on none.", preview["diff"])
        result = self.cli("--apply")
        self.assertEqual(result["files"], preview["files"])
        self.assertEqual(len(result["files"]), 4)
        self.assertEqual(self.tasks.read_bytes().count(b"\r\n"), 2)
        self.assertIn("[x] 1.1 Первый. Depends on none.", self.tasks.read_text())
        self.assertIn("Areas: [src/view]", self.tasks.read_text())
        data = self.map.read_text()
        self.assertIn("## State", data)
        self.assertIn("## Slices", self.roadmap.read_text())
        self.assertIn("Requires MVP", self.priorities.read_text())
        for slug in ("состояние", "state"):
            parts = list(links.parse("map.md", data))
            self.assertEqual(links.address("map.md", data, parts, slug)[0].heading, "State")
        for name in excluded:
            self.assertEqual(original[Path(name)], (self.root / name).read_bytes())
        self.assertEqual(self.cli("--apply")["files"], [])

    def test_filters_and_archive_guard(self):
        self.assertEqual(self.cli("--change", "save")["files"], ["openspec/changes/save/tasks.md"])
        self.assertEqual(len(self.cli("--initiative", "shop")["files"]), 2)
        for args in (dict(change="archive"), dict(change="../save"), dict(initiative="../shop"),
                     dict(change=""), dict(initiative=""), dict(initiative=" ")):
            with self.assertRaises(StateError):
                migrate.migrate(self.project, apply=True, **args)
        self.assertIn("Зависит от", self.tasks.read_text())

    def test_bad_graph_and_symlink_leave_all_documents_alone(self):
        self.tasks.write_text("- [ ] 1.1 Первый. Зависит от 2.2.\n")
        before = self.map.read_bytes()
        with self.assertRaises(StateError):
            migrate.migrate(self.project, apply=True)
        self.assertEqual(self.map.read_bytes(), before)
        self.tasks.unlink()
        self.tasks.symlink_to(self.map)
        with self.assertRaises(StateError):
            migrate.migrate(self.project, apply=True)
        self.assertEqual(self.map.read_bytes(), before)

    def test_dependencies_across_files_in_the_same_change(self):
        self.write("openspec/changes/save/.openspec.yaml", "schema: custom\n")
        self.write("openspec/schemas/custom/schema.yaml",
                   "apply:\n  tracks: '**/tasks.md'\nartifacts:\n  - id: tasks\n    generates: '**/tasks.md'\n")
        self.tasks.write_text("- [x] 1.1 Первый. Depends on none.\n")
        for folder in ("archive/old", "reports", "acceptance", "fixtures"):
            self.write(f"openspec/changes/save/{folder}/tasks.md", "- [ ] 1.1 История. Зависит от — нет.\n")
        self.write("openspec/changes/save/ui/tasks.md", "- [ ] 1.2 Повтор. Зависит от 1.1.\n")
        result = migrate.migrate(self.project, change="save", apply=True)
        self.assertEqual(result["files"], ["openspec/changes/save/ui/tasks.md"])

    def test_product_map_only_with_project_scope(self):
        source = ("# Проект\n## Источники\nТекст.\n## Цель и ограничения\nЦель проекта: Заказы\n"
                  "## История\n```\nЦель проекта: Пример\n```\n")
        product = self.write("docs/product-map.md", source)
        migrate.migrate(self.project, initiative="shop", apply=True)
        self.assertEqual(product.read_text(), source)
        migrate.migrate(self.project, apply=True)
        self.assertIn('## Sources\n<a id="источники"></a>\nТекст.', product.read_text())
        self.assertIn('## Goal and constraints\n<a id="цель-и-ограничения"></a>\nProject goal: Заказы', product.read_text())
        self.assertTrue(product.read_text().endswith("## История\n```\nЦель проекта: Пример\n```\n"))
        self.assertFalse(migrate.migrate(self.project)["files"])

    def test_existing_anchor_keeps_its_section(self):
        self.map.write_text('## Состояние\n<a id="my-state"></a>\nТекст\n## Next\nX\n')
        result = migrate.migrate(self.project, initiative="shop", apply=True)
        self.assertIn("docs/.spydell/shop/map.md", result["line_shifts"])
        text = self.map.read_text()
        parts = list(links.parse("map.md", text))
        for anchor in ("my-state", "состояние", "state"):
            self.assertEqual(links.address("map.md", text, parts, anchor)[0].heading, "State")
