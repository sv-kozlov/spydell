"""Contract of the read-only queue on native apply descriptions."""

import json
import unittest
from copy import deepcopy

from spydell.graph import analyze


def tasks(*lines):
    return [
        {
            "id": str(position),
            "sourcePath": "tasks.md",
            "line": position + 5,
            "description": line.removeprefix("[x] "),
            "done": line.startswith("[x] "),
        }
        for position, line in enumerate(lines, start=1)
    ]


class GraphTests(unittest.TestCase):
    def test_diamond_survives_reordering_and_new_cli_ids(self):
        lines = [
            "[x] 1.1 Основа. Зависит от — нет.",
            "2.1 Экран. Зависит от 1.1. Проверка — тест.",
            "2.2 Сервис. Зависит от 1.1.",
            "3.1 Проверка. Зависит от 2.1, 2.2.",
        ]
        for order in (lines, lines[::-1]):
            actual = analyze(tasks(*order))
            self.assertEqual(actual["issues"], [])
            self.assertEqual(actual["mode"], "explicit")
            self.assertEqual(actual["done"], ["1.1"])
            self.assertCountEqual(actual["ready"], ["2.1", "2.2"])
            self.assertEqual(actual["blocked"], {"3.1": ["2.1", "2.2"]})
        lines[1] = "[x] " + lines[1]
        snapshot = tasks(*lines)
        before = deepcopy(snapshot)
        self.assertEqual(analyze(snapshot)["blocked"], {"3.1": ["2.2"]})
        self.assertEqual(analyze(snapshot, "2.2")["issues"], [])
        self.assertEqual(analyze(snapshot, "2.2")["done"], ["1.1", "2.1"])
        for proposed in ("1.1", "3.1", "4.1"):
            with self.subTest(proposed=proposed):
                self.assertIn(proposed, " ".join(analyze(snapshot, proposed)["issues"]))
        self.assertEqual(snapshot, before)
        snapshot[3]["done"] = True
        broken = analyze(snapshot)
        self.assertEqual(broken["ready"], [])
        self.assertRegex(
            " ".join(broken["issues"]), r"3\.1.*tasks.md:9.*2\.2.*tasks.md:8"
        )
        snapshot[2]["done"] = True
        self.assertEqual(analyze(snapshot)["issues"], [])

    def test_english_and_legacy_fields_share_one_graph(self):
        plan = tasks(
            "[x] 1.1 Start. Depends on none.",
            "2.1 Работа. Зависит от 1.1.",
            "3.1 Finish. Depends on 1.1, 2.1.",
        )
        result = analyze(plan)
        self.assertEqual(result["mode"], "explicit")
        self.assertEqual(result["ready"], ["2.1"])
        self.assertEqual(result["blocked"], {"3.1": ["2.1"]})
        for bad in ("Depends on none. Зависит от 1.1.", "Depends on 1.1, 1.1.",
                    "Depends on 1.1, none.", "Depends on ?.", "Depends on", "Missing."):
            with self.subTest(bad=bad):
                invalid = analyze(tasks("1.1 Start. Depends on none.", "2.1 End. " + bad))
                self.assertTrue(invalid["issues"])
                self.assertFalse(invalid["ready"])

    def test_english_quoted_basis_and_control_aliases(self):
        from spydell import assignments, focus
        from spydell.task_metadata import task_text

        self.assertEqual(task_text("1.1 Нет. (blocked-by: архив W1, x:1.1) Зависит от — нет."),
                         "1.1 Нет. (blocked-by: archive W1, x:1.1) Depends on none.")
        self.assertTrue(analyze(tasks("1.1 First. [profiles: user] Depends on ?."))["issues"])

        basis = 'Execution: light/low; Parallel: none; Basis: '
        text = '1.1 Start. ' + basis + '"depends on 4.3". Depends on none. Areas: [ui, app]'
        self.assertEqual(analyze(tasks(text))["dependencies"], {"1.1": []})
        self.assertEqual(focus.areas(text), {"ui", "app"})
        self.assertIsNone(focus.areas(text + " Области: [api]"))
        self.assertEqual(assignments.task_settings(
            text + " [профили: user] [required-skills.verify: spydell-qa]"),
            (["user"], {"verify": ["spydell-qa"]}))
        for invalid in (
            '1.1 ' + basis + '"Areas: [api]". Depends on none.',
            '1.1 ' + basis + 'proof depends on 1.1. Depends on none.',
        ):
            self.assertTrue(analyze(tasks(invalid))["issues"])
        for markers in ("[profiles: user] [профили: system]",
                        "[обязательные-навыки.verify: spydell-qa] [required-skills.verify: spydell-qa]"):
            with self.assertRaises(ValueError):
                assignments.task_settings(text + " " + markers)

    def test_legacy_order_is_not_a_graph_edge(self):
        source = tasks("3.3 Сначала", "[x] 3.2 Готово", "1.1 Потом")
        result = analyze(source)
        self.assertEqual(result["mode"], "legacy")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["ready"], ["3.3", "1.1"])
        self.assertFalse(result["blocked"])
        self.assertEqual(result["unconfirmed"], ["3.3", "1.1"])
        source[0]["done"] = True
        self.assertEqual(analyze(source)["ready"], ["1.1"])
        self.assertEqual(analyze(source)["dependencies"]["1.1"], [])

    def test_negated_prose_is_not_a_field(self):
        graph = analyze(tasks("1.1 График не зависит от страницы", "1.2 Проверить"))
        self.assertEqual(graph["mode"], "legacy")
        self.assertEqual(graph["ready"], ["1.1", "1.2"])

    def test_quoted_basis_does_not_create_a_dependency_field(self):
        for basis in (
            "проверка зависит от 1.1 и контракта",
            "зависит от 1.1; зависит от 1.3",
            "разные файлы; зависит от 1.3",
            'проверка "а\\б" зависит от 1.1',
        ):
            with self.subTest(basis=basis):
                graph = analyze(tasks(
                    "[x] 1.1 Основа. Зависит от — нет.",
                    "[x] 1.3 Контракт. Зависит от — нет.",
                    "1.2 Проверка. Execution: light/low; Parallel: none; "
                    f"Basis: {json.dumps(basis, ensure_ascii=False)}. Зависит от 1.1.",
                ))
                self.assertEqual(graph["issues"], [])
                self.assertEqual(graph["dependencies"]["1.2"], ["1.1"])
                self.assertEqual(graph["ready"], ["1.2"])
        legacy = analyze(tasks(
            '1.1 Старый список. Execution: light/low; Parallel: none; '
            'Basis: "проверка зависит от 1.2".',
            "1.2 Следующая задача.",
        ))
        self.assertEqual(legacy["mode"], "legacy")
        self.assertEqual(legacy["issues"], [])

    def test_partial_or_legacy_basis_keeps_original_parsing(self):
        for line in (
            '1.1 Старое описание. Basis: "незавершённое описание.',
            '1.1 Execution: light/low; Basis: "незавершённое описание.',
            '1.1 Parallel: none; Basis: "незавершённое описание.',
        ):
            with self.subTest(line=line):
                graph = analyze(tasks(line, "1.2 Следующая задача."))
                self.assertEqual(graph["mode"], "legacy")
                self.assertEqual(graph["issues"], [])
                self.assertEqual(graph["ready"], ["1.1", "1.2"])
        old = analyze(tasks(
            '1.1 Старое описание. Basis: "проверка зависит от 1.2".',
            "1.2 Следующая задача.",
        ))
        self.assertEqual(old["mode"], "explicit")
        self.assertTrue(old["issues"])
        self.assertFalse(old["ready"])

    def test_dependency_adjacent_to_basis_remains_an_explicit_field(self):
        for separator in (";", "; ", ". "):
            with self.subTest(separator=separator):
                graph = analyze(tasks(
                    "1.1 Проверка. Execution: light/low; Parallel: none; "
                    f"Basis: сложный общий API{separator}Зависит от 1.2.",
                    "1.2 Основа.",
                ))
                self.assertEqual(graph["mode"], "explicit")
                self.assertEqual(graph["dependencies"]["1.1"], ["1.2"])
                self.assertTrue(graph["issues"])
                self.assertFalse(graph["ready"])

    def test_basis_prose_does_not_hide_missing_or_duplicated_fields(self):
        first = "1.1 Основа. Зависит от — нет."
        for task in (
            "зависит от 1.1.",
            "зависит от 1.1. Зависит от 1.1. Зависит от — нет.",
            '"зависит от 1.1". Зависит от 1.1. Зависит от — нет.',
            '"незакрытая кавычка. Зависит от 1.1.',
            '"неверный \\q". Зависит от 1.1.',
            '"одна строка"продолжение. Зависит от 1.1.',
            '"зависит от 1.1".',
        ):
            with self.subTest(task=task):
                graph = analyze(tasks(first, "1.2 Проверка. Execution: light/low; "
                                      "Parallel: none; Basis: " + task))
                self.assertTrue(graph["issues"])
                self.assertEqual(graph["ready"], [])
        for task in (
            '1.2 Проверка. Зависит от 1.1. Execution: light/low; Parallel: none; Basis: "зависит от 1.1". Зависит от — нет.',
            '1.2 Проверка. Зависит от 1.1. Зависит от — нет. Execution: light/low; Parallel: none; Basis: "зависит от 1.1".',
        ):
            with self.subTest(task=task):
                graph = analyze(tasks(first, task))
                self.assertTrue(graph["issues"])
                self.assertFalse(graph["ready"])

    def test_unquoted_basis_ambiguity_fails_closed(self):
        for basis in (
            "зависит от 1.1; зависит от 1.3",
            "разные файлы; зависит от 1.3",
            "проверка зависит от 1.1",
        ):
            with self.subTest(basis=basis):
                graph = analyze(tasks(
                    "1.1 Основа. Зависит от — нет.",
                    "1.3 Контракт. Зависит от — нет.",
                    "1.2 Проверка. Execution: light/low; Parallel: none; "
                    f"Basis: {basis}. Зависит от 1.1.",
                ))
                self.assertEqual(graph["mode"], "explicit")
                self.assertTrue(graph["issues"])
                self.assertFalse(graph["ready"])

    def test_control_markers_inside_quoted_basis_are_rejected(self):
        for marker in ("blocked-by: 2.1", "allowed-paths: src", "repository: other", "Области: [tmp]",
                       "[profiles: contract]", "[профили: contract]",
                       "[required-skills.implement: spydell-qa]",
                       "[обязательные-навыки.implement: spydell-qa]"):
            with self.subTest(marker=marker):
                basis = json.dumps("пример " + marker + "; текст", ensure_ascii=False)
                graph = analyze(tasks(
                    "1.1 Первый. Execution: light/low; Parallel: none; "
                    f"Basis: {basis}. (blocked-by: 3.1) Зависит от — нет.",
                    "2.1 Второй. Зависит от — нет.",
                    "3.1 Третий. Зависит от — нет.",
                ))
                self.assertTrue(graph["issues"])
                self.assertFalse(graph["ready"])
                self.assertIn("3.1", graph["dependencies"]["1.1"])

    def test_assignment_checks_basis_even_without_graph(self):
        from spydell import assignments

        for marker in ("[profiles: contract]", "[профили: contract]",
                       "[required-skills.implement: spydell-qa]",
                       "[обязательные-навыки.implement: spydell-qa]",
                       "blocked-by: 2.1", "allowed-paths: src"):
            with self.subTest(marker=marker):
                description = ("1.1 Сделать. Execution: light/low; Parallel: none; Basis: "
                               + json.dumps("пример " + marker, ensure_ascii=False))
                with self.assertRaises(ValueError):
                    assignments.task_settings(description)
                with self.assertRaises(ValueError):
                    assignments.prepare("implement", ["system"], description, [], False)
        valid = ('1.1 Сделать. Execution: light/low; Parallel: none; Basis: "обычная причина". '
                 '[profiles: user] [required-skills.implement: spydell-qa]')
        self.assertEqual(assignments.task_settings(valid), (["user"], {"implement": ["spydell-qa"]}))
        self.assertEqual(assignments.task_settings('1.1 Старое Basis: "[profiles: contract]".'),
                         (["contract"], {}))
        escaped = ('1.1 Сделать. Execution: light/low; Parallel: none; '
                   'Basis: "\\u005bprofiles: contract]".')
        with self.assertRaises(ValueError):
            assignments.task_settings(escaped)

    def test_control_markers_inside_unquoted_basis_are_rejected(self):
        from spydell import assignments

        for marker in ("[profiles: contract]", "[профили: contract]",
                       "[required-skills.implement: spydell-qa]",
                       "[обязательные-навыки.implement: spydell-qa]",
                       "blocked-by: 1.3", "allowed-paths: src", "repository: other", "Области: [tmp]"):
            with self.subTest(marker=marker):
                description = ("1.2 Проверка. Execution: light/low; Parallel: none; "
                               f"Basis: метка {marker}; формально нейтральна. Зависит от 1.1.")
                graph = analyze(tasks("[x] 1.1 Основа. Зависит от — нет.",
                                      "[x] 1.3 Контракт. Зависит от — нет.", description))
                self.assertTrue(graph["issues"])
                self.assertFalse(graph["ready"])
                with self.assertRaises(ValueError):
                    assignments.task_settings(description)
        outside = ('1.2 Проверка. Execution: light/low; Parallel: none; '
                   'Basis: обычное основание. [profiles: user] Зависит от 1.1.')
        self.assertEqual(assignments.task_settings(outside), (["user"], {}))

    def test_malformed_markers_never_fall_back_to_legacy(self):
        for line in [
            "Без номера. Зависит от — нет.",
            "1.2 Второй",
            "1.2 Второй. Зависит от",
            "1.2 Второй. Зависит от 1.1, что-то.",
            "1.2 Второй. Зависит от 1.1, 1.1.",
            "1.2 Второй. Зависит от 1.1. Зависит от — нет.",
        ]:
            with self.subTest(line=line):
                result = analyze(tasks("1.1 Первый. Зависит от — нет", line))
                self.assertIn("tasks.md:7", " ".join(result["issues"]))
                self.assertEqual(result["ready"], [])
        self.assertTrue(analyze(tasks("1.1 Первый. Зависит от ?"))["issues"])

    def test_duplicate_missing_and_cycles_have_locations_and_numbers(self):
        for lines, expected in [
            (["1.1 А", "1.1 Б"], ["1.1", "tasks.md:6", "tasks.md:7"]),
            (["1.1 А. Зависит от 5.2"], ["1.1", "5.2", "tasks.md:6"]),
            (["1.1 А. Зависит от 1.1"], ["1.1", "tasks.md:6", "Цикл"]),
            (
                [
                    "1.1 А. Зависит от 1.2",
                    "1.2 Б. Зависит от 2.1",
                    "2.1 В. Зависит от 1.1",
                ],
                ["1.1", "1.2", "2.1", "→", "tasks.md:6", "tasks.md:7", "tasks.md:8"],
            ),
        ]:
            with self.subTest(lines=lines):
                result = analyze(tasks(*lines))
                for fragment in expected:
                    self.assertIn(fragment, " ".join(result["issues"]))
                self.assertEqual(result["ready"], [])


class NumericConstraints(unittest.TestCase):
    def test_declared_cycle_unknown_and_early_completion_are_errors(self):
        for lines in [
            ("1.1 A (blocked-by: 2.1)", "2.1 B (blocked-by: 1.1)"),
            ("1.1 A (blocked-by: 9.9)",),
            ("1.1 A (blocked-by: 1.1)",),
            ("[x] 1.1 A (blocked-by: 2.1)", "2.1 B"),
        ]:
            with self.subTest(lines=lines):
                graph = analyze(tasks(*lines))
                self.assertTrue(graph["issues"])
                self.assertFalse(graph["ready"])

    def test_group_reference_and_mixed_external_condition(self):
        graph = analyze(
            tasks("1.1 A (blocked-by: 2, 2.1, P2, base:3.1)", "2.1 B", "2.2 C")
        )
        self.assertEqual(graph["issues"], [])
        self.assertEqual(graph["dependencies"]["1.1"], ["2.1", "2.2"])
        self.assertEqual(graph["ready"], ["2.1", "2.2"])

    def test_numeric_blocker_still_applies_with_explicit_fields(self):
        graph = analyze(
            tasks(
                "1.1 A (blocked-by: 2.1) Зависит от — нет.",
                "2.1 B. Зависит от — нет.",
                "3.1 C. Зависит от — нет.",
            )
        )
        self.assertEqual(graph["ready"], ["2.1", "3.1"])

    def test_forward_reference_does_not_chain_unrelated_lines(self):
        graph = analyze(tasks("1.1 A (blocked-by: 3.1)", "2.1 B", "3.1 C"))
        self.assertEqual(graph["issues"], [])
        self.assertEqual(graph["dependencies"], {"1.1": ["3.1"], "2.1": [], "3.1": []})

    def test_group_scope_uses_each_tracking_file_and_optional_period(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            data = tasks(
                "1.1 A. Зависит от — нет.",
                "1.2 B. Зависит от — нет.",
                "2.1 C. Зависит от — нет.",
            )
            nested = directory / "sub/tasks.md"
            nested.parent.mkdir()
            nested.write_text("## 1 Данные (blocked-by: 2.1)\n", encoding="utf-8")
            data[0]["sourcePath"] = str(nested)
            graph = analyze(data, directory=directory)
            self.assertEqual(graph["ready"], ["1.2", "2.1"])
            self.assertEqual(graph["dependencies"]["1.1"], ["2.1"])

    def test_numeric_graph_invariant_to_order_and_marks(self):
        lines = [
            "1.1 Base",
            "1.2 Stand (blocked-by: P2)",
            "2.1 SOAP (blocked-by: 1.1)",
            "4.1 Upload (blocked-by: 1.1)",
            "6.1 MVP (blocked-by: 2, 4)",
        ]
        expected = {
            "1.1": [],
            "1.2": [],
            "2.1": ["1.1"],
            "4.1": ["1.1"],
            "6.1": ["2.1", "4.1"],
        }
        for seq in (lines, lines[::-1], [lines[2], *lines[:2], *lines[3:]]):
            graph = analyze(tasks(*seq))
            self.assertEqual(graph["dependencies"], expected)
            self.assertEqual(graph["issues"], [])
        lines[0] = "[x] " + lines[0]
        ready = analyze(tasks(*lines))
        self.assertEqual(ready["dependencies"], expected)
        self.assertCountEqual(ready["ready"], ["1.2", "2.1", "4.1"])
