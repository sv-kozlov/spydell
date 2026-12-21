"""Contract of the read-only queue on native apply descriptions."""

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
