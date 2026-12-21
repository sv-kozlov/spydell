import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import links
from spydell.index import Index

MAP = "docs/.spydell/pay/map.md"
SPEC = "openspec/specs/pay/spec.md"
CHANGE = "openspec/changes/next/"
PROPOSAL = CHANGE + "proposal.md"
DELTA = CHANGE + "specs/pay/spec.md"


class ContextTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.index = Index(self.root)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_scoped_decisions(self):
        self.write(
            MAP,
            "# Решения\n| R9_Q11 | Владелец, №11 | Только чтение |\n| R9_Q110 | Владелец, №110 | По №11 |",
        )
        self.write(PROPOSAL, "[Карта](../../../docs/.spydell/pay/map.md)")
        self.write(
            DELTA,
            "### Requirement: R10 Чтение\n\nMUST читать. Основание R9_Q11.\n#### Scenario: Просмотр\nТолько пример.",
        )
        self.write(CHANGE + "tasks.md", "- [ ] 1.1 Редактировать? См. №11")
        other = MAP.replace("pay", "other")
        self.write(other, "| R9_Q11 | Владелец, №11 | Другая область |")
        for q in ["Можно записать по решению №11?", "R9_Q11", "R10"]:
            result = self.index.search(q, change="next")
            self.assertEqual([], result["issues"])
            self.assertEqual(
                {(MAP, 2), (DELTA, 1)}, {(h["path"], h["line"]) for h in result["hits"]}
            )
            self.assertTrue(
                all(h["required"] and "пример" not in h["text"] for h in result["hits"])
            )
        result = self.index.search("№11")
        self.assertEqual({MAP, other}, {h["path"] for h in result["hits"]})
        self.assertTrue(result["issues"])
        result = self.index.search("R9_Q11", paths=[other])
        self.assertEqual([other], [h["path"] for h in result["hits"]])

    def test_incremental_links(self):
        self.write(
            SPEC, "### Requirement: F1 Экран\n[условие](../../../policy.md#для-клиента)"
        )
        path = self.write(
            "policy.md", "# Для клиента\nMUST сохранить.\n# Другое\nНе относится."
        )
        with patch.object(links, "parse", wraps=links.parse) as parse:
            first = self.index.search("Экран")
            self.assertEqual(2, parse.call_count)
            stamp = path.stat().st_mtime_ns
            path.write_text(path.read_text().replace("сохранить", "запретить"))
            os.utime(path, ns=(stamp, stamp))
            second = self.index.search("Экран")
            self.assertEqual(3, parse.call_count)
            self.assertTrue(second["hits"][1]["required"])
            self.assertIn("сохранить", first["hits"][1]["text"])
            self.assertIn("запретить", second["hits"][1]["text"])
            self.assertNotIn("Другое", str(second))
            path.unlink()
            result = self.index.search("Экран")
            self.assertIn("policy.md", str(result["issues"]))
            self.assertNotIn("запретить", str(result))
            self.write("policy.md", "# Для клиента\nСнова доступно")
            self.assertIn("Снова", str(self.index.search("Экран")))

    def test_distinct_roots(self):
        self.write("A/" + MAP, "| R9_Q11 | №11 | Первый |")
        self.write("B/" + MAP, "| R9_Q11 | №11 | Второй [проверка](policy.md) |")
        self.write("B/docs/.spydell/pay/policy.md", "").write_bytes(b"\xff")
        self.assertIn("Первый", str(Index(self.root / "A").search("№11")))
        second = Index(self.root / "B").search("№11")
        self.assertNotIn("Первый", str(second))
        self.assertIn("Второй", str(second))
        self.assertIn("policy.md", str(second["issues"]))

    def test_archive(self):
        self.write("AGENTS.md", "Хранение по правилам")
        self.write(MAP, "| R3_Q1 | №1 | Хранение решено |")
        self.write("docs/note.md", "Хранение прочее")
        self.write(SPEC, "Хранение 30 дней")
        self.write(DELTA, "Хранение 7 дней")
        first = self.index.search("Хранение")
        self.assertEqual(
            {"spec", "change", "rule", "decision"}, {h["kind"] for h in first["hits"]}
        )
        archive = self.root / "openspec/changes/archive/old"
        archive.parent.mkdir(parents=True)
        (self.root / CHANGE).rename(archive)
        self.write(SPEC, "Хранение 90 дней")
        current = self.index.search("Хранение")
        self.assertIn("90 дней", str(current))
        self.assertNotIn("7 дней", str(current))
        history = self.index.search("Хранение", history=True)
        self.assertEqual(
            ["Хранение 7 дней"],
            [h["text"] for h in history["hits"] if h["kind"] == "history"],
        )
        self.assertEqual(current, self.index.search("Хранение"))
        self.write(
            SPEC, "Хранение [ранее](../../changes/archive/old/specs/pay/spec.md)"
        )
        self.assertEqual("history", self.index.search("Хранение")["hits"][-1]["kind"])

    def test_cjm(self):
        self.write("docs/cjm.md", "# Шаг оплаты\n[ошибка](error.md#отказ)")
        self.write(
            "docs/error.md",
            "# Отказ\n[Кнопка](component.md#disabled)\n[макет](view.pen#screen8)\n# Успех\nДругой экран",
        )
        self.write("docs/component.md", "# Disabled\n[цвет](tokens.md#danger)")
        self.write("docs/tokens.md", "# Danger\nRed500 [назад](cjm.md#шаг-оплаты)")
        self.write("docs/view.pen", "Не открывать")
        result = self.index.search("Шаг оплаты")
        self.assertEqual(4, len(result["hits"]))
        self.assertFalse(result["issues"])
        self.assertIn("screen8", str(result))
        self.assertIn("Red500", str(result))
        self.assertNotIn("Успех", str(result))
        self.assertNotIn("Не открывать", str(result))
        self.assertIn("не проверен", str(result["notes"]))
        self.write(
            "docs/error.md", "# Отказ\n[макет](missing.pen) [цвет](tokens.md#old)"
        )
        result = self.index.search("Шаг оплаты")
        self.assertIn("идентификатор", str(result["issues"]))
        self.assertIn("missing.pen", str(result["issues"]))
        self.assertIn("tokens.md#old", str(result["issues"]))

    def test_code_and_contracts(self):
        self.write(
            SPEC,
            "#### Scenario: Восстановление\n[код](../../../src/service.py#L2-L3) [проверка](../../../tests/test_service.py#L1) [api](../../../api.yaml) [proto](../../../api.proto)",
        )
        self.write("src/service.py", "пропуск\nобработчик\nвозврат\nпропуск")
        self.write("tests/test_service.py", "проверка\nпропуск")
        self.write("src/other.py", "Восстановление")
        self.write("api.yaml", "openapi: 3")
        self.write("api.proto", "service Demo")
        result = self.index.search("Восстановление")
        self.assertEqual(["api.proto", "api.yaml"], result["contracts"])
        self.assertEqual(["spec", "code", "test"], [h["kind"] for h in result["hits"]])
        self.assertNotIn("пропуск", str(result))
        self.assertNotIn("src/other.py", self.index._cache)
        self.assertTrue(result["notes"])
        self.assertIn(
            "обработчик", str(self.index.search("", paths=["src/service.py#L2"]))
        )

    def test_no_sideways_reads(self):
        root = self.root / "root"
        self.write("other.md", "чужой")
        self.write("root/docs/inner/.git/HEAD", "чужой")
        self.write("root/docs/inner/map.md", "чужой")
        self.write("root/docs/.spydell/secrets.md", "чужой")
        self.write("root/.git/key.md", "чужой")
        (root / "link.md").symlink_to(self.root / "other.md")
        targets = [
            "../other.md",
            str(self.root / "other.md"),
            "link.md",
            ".git/key.md",
            "docs/inner/map.md",
            "docs/.spydell/secrets.md",
        ]
        index = Index(root)
        result = index.search("", paths=targets)
        self.assertFalse(result["hits"])
        self.assertTrue(result["issues"])
        self.write("root/AGENTS.md", "Запрет [адрес](../other.md) [адрес](link.md)")
        result = index.search("Запрет")
        self.assertEqual(2, len(result["issues"]))
        self.assertNotIn("чужой", str(result))

    def test_full_package(self):
        self.write(DELTA, "### Requirement: R10\n\nПолный текст\n")
        self.write(PROPOSAL, "# Пакет\n\nПредложение")
        self.write("openspec/changes/other/proposal.md", "Чужой пакет")
        result = self.index.search("", change="next", full=True)
        self.assertEqual({DELTA, PROPOSAL}, {h["path"] for h in result["hits"]})
        for hit in result["hits"]:
            self.assertEqual((self.root / hit["path"]).read_text(), hit["text"])

    def test_dependencies_and_candidates(self):
        tasks = CHANGE + "tasks.md"
        self.write(
            tasks,
            "- [ ] 1.1 Проверить вход. Зависит от — нет.\n- [ ] 1.2 Проверить вход. Зависит от — нет.",
        )
        self.assertEqual(1, len(self.index.search("1.2")["hits"]))
        self.write(
            tasks,
            "- [ ] 1.1 Первая. Зависит от — нет.\n- [ ] 1.2 Проверить вход. Зависит от 1.1.",
        )
        result = self.index.search("1.2")
        self.assertEqual(2, len(result["hits"]))
        self.assertTrue(result["hits"][1]["required"])
        self.write(SPEC, "#### Scenario: restore\nЗапуск.")
        self.write("tests/test_restore.py", "def test_restore(): pass")
        possible = self.index.search("restore", paths=[SPEC, "tests/test_restore.py"])
        self.assertTrue(all(not h["required"] for h in possible["hits"]))
        self.assertIn("Покрытие не подтверждено", str(possible))
