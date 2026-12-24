"""Path-aware matrix validation, including repeated scenario headings (Q67)."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spydell.trace import inspect

SPEC = """## ADDED Requirements
### Requirement: K1 Экспорт
#### Scenario: Запись
- WHEN онлайн
- THEN запись сохранена
"""

HEADER = """| Возможность | Требование | Сценарий | Тест |
|---|---|---|---|
"""
ROW = "| {path} | K1 Экспорт | Запись | test_export |\n"


class TraceTests(unittest.TestCase):
    def test_list_examples_are_not_matrix_rows_or_results(self):
        from spydell import trace

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "acceptance.md"
            path.write_text("1. ~~~md\n   | ID | Status | Evidence |\n   |---|---|---|\n"
                            "   | hidden | passed | example |\n   ~~~\n\n"
                            "| ID | Status | Evidence |\n|---|---|---|\n| real | passed | observed |\n")
            self.assertEqual([row[1] for row in trace._legacy(path, path.name, [])[2]], ["real"])
            path.write_text("- ```md\n  " + (HEADER + ROW.format(path="example")).replace("\n", "\n  ")
                            + "```\n\n" + HEADER + ROW.format(path="real"))
            rows = list(trace._rows(path, []))
            self.assertEqual(len(rows), 1)
            self.assertIn("real", rows[0][1].values())

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.spec = self.write("specs/a/export/spec.md", SPEC)
        self.matrix = self.write(
            "acceptance/spec-matrix.md", HEADER + ROW.format(path="")
        )

    def write(self, name, text):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_old_unique_links_and_removed_requirements(self):
        self.spec.write_text(
            SPEC
            + "\n## REMOVED Requirements\n### Requirement: Old\n#### Scenario: Deleted\n"
        )
        self.matrix.write_text(
            "| Requirement | Scenario | Test |\n|---|---|---|\n| K1 Экспорт | Запись | test_export |\n"
        )
        self.assertEqual(inspect(self.directory), [])
        self.matrix.write_text(
            self.matrix.read_text() + "| K1 Экспорт | Deleted | wrong |\n"
        )
        self.assertIn("Deleted", " ".join(inspect(self.directory)))

    def test_nested_capability_paths_resolve_before_coverage(self):
        self.write("specs/b/export/spec.md", SPEC)
        issues = " ".join(inspect(self.directory))
        self.assertIn("a/export/spec.md:3", issues)
        self.assertIn("b/export/spec.md:3", issues)
        self.matrix.write_text(HEADER + ROW.format(path="specs/a/export/spec.md"))
        issues = " ".join(inspect(self.directory))
        self.assertIn("b/export/spec.md:3", issues)
        self.assertNotIn("a/export/spec.md:3", issues)
        self.matrix.write_text(self.matrix.read_text() + ROW.format(path="b/export"))
        self.assertEqual(inspect(self.directory), [])

    def test_qa_can_use_unambiguous_path_from_matrix(self):
        self.write("specs/b/export/spec.md", SPEC)
        first = ROW.format(path="[A](../specs/a/export/spec.md)").replace(
            "test_export", "Q03"
        )
        self.matrix.write_text(HEADER + first + ROW.format(path="b/export"))
        plan = self.write(
            "acceptance/qa-plan.md", "| ID | Сценарий |\n|---|---|\n| Q03 | Запись |\n"
        )
        self.assertEqual(inspect(self.directory), [])
        plan.write_text(
            "| ID | Путь | Сценарий |\n|---|---|---|\n| Q03 | b/export | Запись |\n"
        )
        self.assertIn("Q03", " ".join(inspect(self.directory)))

    def test_qa_case_id_must_match_the_matrix_grammar(self):
        self.matrix.write_text(HEADER + ROW.format(path="").replace("test_export", "Q-03"))
        self.write("acceptance/qa-plan.md", "| ID | Scenario |\n|---|---|\n| Q-03 | Запись |\n")
        self.assertIn("ID кейса должен иметь формат", " ".join(inspect(self.directory)))

    def test_q67_duplicate_heading_cannot_share_one_or_two_rows(self):
        self.spec.write_text(
            SPEC + "#### Scenario: Запись\n- WHEN офлайн\n- THEN повтор\n"
        )
        for rows in [1, 2]:
            self.matrix.write_text(HEADER + ROW.format(path="a/export") * rows)
            issues = " ".join(inspect(self.directory))
            self.assertIn("a/export/spec.md:3", issues)
            self.assertIn("a/export/spec.md:6", issues)
            self.assertIn("неоднознач", issues.lower())
        self.spec.write_text(
            SPEC + "#### Scenario: Повтор\n- WHEN офлайн\n- THEN повтор\n"
        )
        self.assertIn("Повтор", " ".join(inspect(self.directory)))
        self.matrix.write_text(
            HEADER
            + ROW.format(path="a/export")
            + "| a/export | K1 Экспорт | Повтор | test_retry |\n"
        )
        self.assertEqual(inspect(self.directory), [])

    def test_unknown_and_misdirected_qa_cases(self):
        self.spec.write_text(SPEC + "#### Scenario: Отказ\n")
        self.matrix.write_text(
            HEADER
            + ROW.format(path="").replace("test_export", "Q67")
            + "| | K1 Экспорт | Отказ | test_error |\n"
        )
        self.assertIn("Q67", " ".join(inspect(self.directory)))
        header = "| ID | Scenario |\n|---|---|\n"
        plan = self.write("acceptance/qa-plan.md", header + "| Q67 | Отказ |\n")
        self.assertIn("Q67", " ".join(inspect(self.directory)))
        plan.write_text(header + "| Q67 | Запись |\n")
        self.assertEqual(inspect(self.directory), [])
        plan.write_text(plan.read_text() + "| Q67 | Запись |\n")
        self.assertIn("Q67", " ".join(inspect(self.directory)))

    def test_matrix_missing_empty_or_broken(self):
        self.matrix.unlink()
        self.assertIn("spec-matrix.md", " ".join(inspect(self.directory)))
        for text in [
            HEADER,
            HEADER + "| | K1 Экспорт | Запись |\n",
            HEADER + ROW.format(path="").replace("test_export", "—"),
        ]:
            with self.subTest(text=text):
                self.matrix.write_text(text)
                self.assertTrue(inspect(self.directory))

    def test_identical_names_in_a_different_requirement_do_not_count(self):
        self.spec.write_text(
            SPEC + "### Requirement: K2 Импорт\n#### Scenario: Отказ\n"
        )
        self.matrix.write_text(HEADER + ROW.format(path="").replace("Запись", "Отказ"))
        issues = " ".join(inspect(self.directory))
        for fragment in [
            "K1 Экспорт",
            "K2 Импорт",
            "Запись",
            "Отказ",
            "spec-matrix.md:3",
        ]:
            self.assertIn(fragment, issues)
