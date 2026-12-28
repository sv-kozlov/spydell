"""Lossless migration of map and roadmap syntax."""

import unittest

from skills.spydell.scripts import check
from spydell import links
from spydell.migrate_maps import translate


class MigrateMaps(unittest.TestCase):
    def converted(self, name, source):
        result = translate(name, source)
        self.assertEqual(translate(name, result), result)
        return result

    def test_map_preserves_anchors_and_only_changes_metadata(self):
        path = "docs/.spydell/work/map.md"
        source = ("# Состояние проекта\n## Принятые решения\n| Код | Решение |\n|---|---|\n"
                  "| R1_Q1 | решение владельца [ссылка](#открытый-фронтир) |\n"
                  "## Открытый фронтир\n№55. Следующий свободный номер — 56.\n"
                  "| Код | Тип | Статус | Вопрос |\n|---|---|---|---|\n"
                  "| R1_Q2 | действие | закрыт | Статус: закрыт |\n"
                  "### R1_Q3\n<!-- spydell:question:abc:R1_Q3 -->\n"
                  "**Статус:** решение владельца. Текст ответа.\n**№3.** Статус: закрыт")
        result = self.converted(path, source)
        for expected in ("## Accepted decisions", "| Code | Decision |", "## Open frontier",
                         "| R1_Q1 | решение владельца [ссылка](#открытый-фронтир) |",
                         "№55. Next available number — 56.", "| R1_Q2 | action | closed | Статус: закрыт |",
                         "<!-- spydell:question:abc:R1_Q3 -->", "**Status:** owner decision. Текст ответа."):
            self.assertIn(expected, result)
        self.assertTrue(result.endswith("**№3.** Статус: закрыт"))
        parts = list(links.parse(path, result))
        for anchor in ("открытый-фронтир", "open-frontier"):
            self.assertEqual(links.address(path, result, parts, anchor)[0].heading, "Open frontier")

    def test_roadmap_table_and_cards_preserve_meaning_and_layout(self):
        source = ("## Срезы\r\n| ID | Срез | Волна | Состояние | Предшественники | Change | Репозиторий | Исполнение | Параллельно с |\r\n"
                  "|---|---|---|---|---|---|---|---|---|\r\n"
                  "| A |  Название \\| среза | 1 | candidate | нет | `base` | код | средняя / высокий | B |\r\n"
                  "### B — Второй\r\n- **Волна**: 1  \r\nИсполнение:  лёгкая/низкий\r\nПараллельно с: A\r\n"
                  "### C — Итог\r\nПредшественник: A, B\r\nРепозиторий: https://ex.org/Волна")
        result = self.converted("roadmap.md", source)
        self.assertNotIn("\n", result.replace("\r\n", ""))
        self.assertIn("| A |  Название \\| среза | 1 | candidate | none | `base` | код | medium / high | B |", result)
        self.assertIn("- **Wave**: 1  \r\nExecution:  light/low\r\nParallel with: A", result)
        self.assertTrue(result.endswith("Predecessor: A, B\r\nRepository: https://ex.org/Волна"))
        before, after = map(check.parse_roadmap, (source, result))
        self.assertEqual(list(before), list(after))
        for key in before:
            for field in ("title", "wave", "state", "deps", "parallel", "repo", "change"):
                self.assertEqual(before[key][field], after[key][field])
            self.assertEqual(check.execution_parts(before[key]["execution"]),
                             check.execution_parts(after[key]["execution"]))

    def test_examples_and_free_text_are_not_migrated(self):
        notes = "## История\n### Проект — пример\nВолна: цунами\n"
        self.assertEqual(self.converted("roadmap.md", notes), notes)
        quote = "Владелец сказал «Следующий свободный номер — 56»."
        self.assertIn(quote, self.converted("map.md", "## Открытый фронтир\n" + quote))
        with self.assertRaises(ValueError):
            translate("map.md", "### R2_Q1\n**Статус:** закрыт.\n**Status:** answered.")
        text = ("# Срезы\nВолна: дата\n<!--\n## Срезы\n-->\n"
                "~~~md\n## Срезы\n### ID — название\nВолна: 1\n~~~\n"
                "    ## Срезы\n`Исполнение: лёгкая/низкий`\n## История\n"
                "| ID | Срез |\n|---|---|\n| A | текст |\n")
        self.assertEqual(self.converted("roadmap.md", text), text)
        self.assertEqual(self.converted("report.md", "## Состояние\n"), "## Состояние\n")
        self.assertEqual(self.converted("archive/plan/map.md", "## Состояние\n"), "## Состояние\n")

    def test_map_card_status_is_separate_from_user_text(self):
        source = ("## Принятые решения\n## Решения владельца при приёмке A1\n### R2_Q1\n"
                  "**Статус:** подготовлен к показу; ответ не подтверждён.\n"
                  "**№1.** Вариант «решение владельца»?\n")
        result = self.converted("map.md", source)
        self.assertIn("## Решения владельца при приёмке A1\n", result)
        self.assertIn("**Status:** prepared. The answer is unconfirmed.\n", result)
        self.assertIn("**№1.** Вариант «решение владельца»?\n", result)

    def test_existing_english_and_legacy_state_values(self):
        source = ("## Slices\n| ID | Slice | State | Execution |\n|---|---|---|---|\n"
                  "| A | Принят | принят | лёгкая/максимальный |\n"
                  "| B | Реализован | реализована | strong/high |\n"
                  "| C | Ожидает | ждёт ответа | — |\n")
        result = self.converted("roadmap.md", source)
        self.assertIn("| A | Принят | accepted | light/max |", result)
        self.assertIn("| B | Реализован | implemented | strong/high |", result)
        self.assertIn("| C | Ожидает | ждёт ответа | — |", result)

    def test_reject_ambiguous_sections_and_fields(self):
        for name, source in (
            ("map.md", "## State\nOld\n## Состояние\nNew\n"),
            ("roadmap.md", "## Срезы\n| ID | Wave | Волна |\n|---|---|---|\n| A | 1 | 2 |\n"),
            ("roadmap.md", "### X — Тест\nВолна: 1\nWave: 2\n"),
            ("roadmap.md", "## Срезы\n| ID | Волна |\n|---|---|\n| A | 1 |\n| A | 2 |\n"),
            ("map.md", "## Назначение\n### R1_Q1\n### R1_Q1\n"),
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                translate(name, source)
