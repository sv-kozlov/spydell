import json
import unittest

from evals.interview_semantic import cases, prepare


class SemanticReview(unittest.TestCase):
    def test_isolated_input(self):
        source, draft = '«[шум]»\nКто?', 'Кто подтвердил «А»?'
        system, user = prepare(source, draft)
        self.assertEqual(system["role"], "system")
        self.assertNotIn("## Response format", system["content"])
        self.assertNotIn(draft, system["content"])
        self.assertEqual(user["role"], "user")
        self.assertEqual(json.loads(user["content"]),
                         {"исходная реплика": source, "черновик": draft})

    def test_missing_text(self):
        for bad in (None, "", "   ", []):
            with self.assertRaises(ValueError):
                prepare("текст", bad)
            with self.assertRaises(ValueError):
                prepare(bad, "текст")

    def test_pairs_share_only_the_source(self):
        requests = {}
        for case in cases():
            pair = requests.setdefault(case["case"], {})
            self.assertNotIn(case["variant"], pair)
            pair[case["variant"]] = json.loads(case["messages"][1]["content"])
        self.assertEqual(len(requests), 10)
        for pair in requests.values():
            a, b = pair["valid"], pair["flawed"]
            self.assertEqual(a["исходная реплика"], b["исходная реплика"])
            self.assertNotEqual(a["черновик"], b["черновик"])
