import unittest

from spydell.context import AUTO_PAGE_CHARS, Answers, classify, compare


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
        self.assertFalse(result["complete"])
        self.assertTrue(result["required_complete"])
        self.assertEqual(result["omitted"], 1)
        self.assertEqual(self.cache.render(self.key, [self.example, self.rule], [],
                                          budget=result["budget_needed"])["hits"],
                         [self.rule, self.example])
        self.assertIn("постраничной выдачи", result["over_budget"])

    def test_reuse_keeps_hot_base_and_evicts_cold_base(self):
        hits = [self.rule, self.example]
        versions = [self.cache.render((str(i),), hits, [])["version"] for i in range(32)]
        def repeat(i):
            return self.cache.render((str(i),), hits, [], previous=versions[i])
        self.assertEqual(repeat(0)["mode"], "delta")
        self.cache.render(("new",), hits, [])
        self.assertEqual(repeat(0)["hits"], [self.rule])
        self.assertEqual(repeat(1)["mode"], "full")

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

    def test_large_required_context_is_paged_without_losing_conditions(self):
        hits = [hit("Ограничение " + str(i) + " " + "x" * 5000, "rule", True, line=i)
                for i in range(1, 5)]
        page = self.cache.render(self.key, hits, [], budget=1)
        self.assertEqual(page["page_limit"], AUTO_PAGE_CHARS)
        self.assertFalse(page["complete"])
        content = "".join(row["text"] for row in page["hits"])
        self.assertTrue(page.get("cursor"))
        while page.get("cursor"):
            page = self.cache.render(self.key, hits, [], budget=1,
                                     limit=AUTO_PAGE_CHARS, cursor=page["cursor"])
            content += "".join(row["text"] for row in page["hits"])
        self.assertTrue(page["complete"])
        self.assertEqual(content, "".join(h["text"] for h in hits))

    def test_automatic_page_cursor_restarts_when_a_condition_changes(self):
        hits = [hit("Нельзя " + "x" * AUTO_PAGE_CHARS, "rule", True)]
        page = self.cache.render(self.key, hits, [], budget=1)
        changed = [dict(hits[0], text=hits[0]["text"] + "!")]
        result = self.cache.render(self.key, changed, [], budget=1,
                                   limit=page["page_limit"], cursor=page["cursor"])
        self.assertTrue(result["restart"])
        self.assertFalse(result["complete"])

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

    def test_negated_status_is_not_promoted(self):
        for text in (
            "Решение не утверждено",
            "Решение ещё не было согласовано",
            "Подтверждение ещё не было проверено",
            "Result not yet verified",
            "Approved, but not verified",
            "Работа навыков не проверена | Записать, что проверено",
            "Сборка не подтверждена; проверено на другой версии",
            "Результат не утверждён, но другой утверждено",
        ):
            with self.subTest(text=text):
                row = hit(text, "decision")
                self.assertEqual(classify(row), "other")
                result = compare([row])
                self.assertFalse(result["rule"] or result["observed"])
        self.assertEqual(classify(hit("Не менять API. Согласовано", "decision")), "rule")
        self.assertEqual(classify(hit("Verified. Retention: 7 days")), "observed")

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
