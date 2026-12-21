import unittest

from spydell.context import Answers, compare


def hit(text, kind="doc", required=False, path="docs/rule.md", line=1):
    return {
        "text": text,
        "kind": kind,
        "path": path,
        "line": line,
        "required": required,
    }


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.cache = Answers()
        self.key = ("project", "ask", "area", "session", "agent")
        self.rule = hit("Нельзя менять API", "rule", True)
        self.example = hit("Example " * 80, line=2)

    def test_limit_keeps_constraints(self):
        result = self.cache.render(self.key, [self.example, self.rule], [], budget=2)
        self.assertIn(self.rule, result["hits"])
        self.assertNotIn(self.example, result["hits"])
        self.assertTrue(result["over_budget"])

    def test_parts_and_invalidation(self):
        page = self.cache.render(self.key, [self.rule, self.example], [], limit=128)
        self.assertFalse(page["complete"])
        final = self.cache.render(
            self.key, [self.rule], [], limit=128, cursor=page["cursor"]
        )
        self.assertTrue(final["restart"])
        self.assertFalse(final["complete"])
        content = ""
        while True:
            content += "".join(row["text"] for row in page["hits"])
            if not page.get("cursor"):
                break
            page = self.cache.render(
                self.key,
                [self.rule, self.example],
                [],
                limit=128,
                cursor=page["cursor"],
            )
        self.assertEqual(content, self.rule["text"] + self.example["text"])
        self.assertTrue(page["complete"])

    def test_previous_and_recipient(self):
        hits = [self.example, self.rule]
        version = self.cache.render(self.key, hits, [])["version"]
        repeat = self.cache.render(self.key, hits, [], previous=version)
        self.assertEqual(repeat["hits"], [self.rule])
        self.assertEqual(repeat["mode"], "delta")
        for key in [("other", *self.key[1:]), (*self.key[:-1], "b")]:
            self.assertEqual(
                self.cache.render(key, hits, [], previous=version)["mode"], "full"
            )
        missing = self.cache.render(
            self.key, [self.rule], ["missing"], previous=version
        )
        self.assertTrue(missing["unavailable"])
        self.assertFalse(missing["complete"])

    def test_norm_goal_fact(self):
        rows = [
            hit("Retention: 30 дней", "spec"),
            hit("Согласовано. Retention: 90 дней", "change", line=2),
            hit("Проверено. Retention: 7 дней", "doc", line=3),
        ]
        self.assertEqual(compare(rows)["deviations"][0]["expected"], "30 дней")
        rows[-1]["text"] = "Проверено. Retention: 30 дней"
        self.assertFalse(compare(rows)["deviations"])
        rows[1]["text"] = "Черновик. Retention: 90 дней"
        self.assertFalse(compare(rows)["goal"])
        self.assertTrue(compare(rows)["draft"])

    def test_scoped_replacement(self):
        rows = [
            hit("R2_Q1 Согласовано v1 v2. Retention: 30 дней", "decision"),
            hit(
                "R3_Q2 Согласовано v2. Заменяет R2_Q1. Retention: 90 дней",
                "decision",
                line=2,
            ),
        ]
        self.assertEqual(compare(rows, "v1")["rule"][0]["line"], 1)
        self.assertEqual(compare(rows, "v2")["superseded"][0]["line"], 1)
        self.assertEqual(compare(rows, "v2")["rule"][0]["line"], 2)
        self.assertFalse(compare(rows)["superseded"])
        rows[1]["text"] = "Согласовано v2. Retention: 90 дней"
        self.assertTrue(compare(rows, "v2")["conflicts"])
