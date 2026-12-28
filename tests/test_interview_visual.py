import json
import unittest
from pathlib import Path

from evals.interview_visual import cases
from skills.spydell.scripts.questions import preview


def series(n, presentation="shared", difficulty="medium"):
    return [dict(key=str(i), topic="report", text=f"Show {i}?", difficulty=difficulty,
                 presentation=presentation, visual_id="report-v1") for i in range(n)]


class InterviewVisual(unittest.TestCase):
    def check_blocks(self, pending, expected, **kwargs):
        history = []
        for size in expected:
            item = preview(len(history), history, pending, **kwargs)
            self.assertEqual(len(item["block"]), size)
            self.assertEqual(item["last"], len(history) + size)
            self.assertEqual(item["history"], history + item["block"])
            history = item["history"]
        self.assertEqual([q["key"] for q in history], [q["key"] for q in pending])
        self.assertEqual(preview(len(history), history, pending)["block"], [])

    def test_limit_by_display_and_difficulty(self):
        self.check_blocks(series(7), [4, 3])
        self.check_blocks(series(4, difficulty="complex"), [2, 2])
        self.check_blocks(series(5), [2, 2, 1], visible_limit=2)
        self.check_blocks(series(5, "diagram"), [2, 2, 1])
        self.check_blocks(series(3, "text"), [1, 1, 1], visible_limit=1)
        for form in ("comparison", "prototype", "animation", "voice"):
            with self.subTest(form=form):
                self.check_blocks(series(3, form), [1, 1, 1])

    def test_shared_id_and_mixed_limits(self):
        pending = series(5)
        for q in pending[3:]:
            q["visual_id"] = "report-v2"
        self.check_blocks(pending, [3, 2])
        pending[2]["presentation"] = "animation"
        self.check_blocks(pending, [2, 1, 2])
        pending = series(4)
        pending[1]["difficulty"] = "complex"
        self.check_blocks(pending, [2, 2])

    def test_visible_material_during_call(self):
        self.check_blocks(series(8), [3, 3, 2], visible_limit=3)
        self.check_blocks(series(10), [4, 3, 3], visible_limit=4)
        self.check_blocks(series(11), [4, 4, 3], visible_limit=5)
        self.check_blocks(series(4, "voice"), [1, 1, 1, 1], visible_limit=4)
        pending = series(7)
        for item in pending[3:]:
            item["visual_id"] = "second"
        self.check_blocks(pending, [3, 4], visible_limit=5)

    def test_reflow_preserves_ids_and_eligibility(self):
        pending = series(5)
        pending[-1]["requires"] = [1]
        first = preview(0, [], pending, visible_limit=2)
        second = preview(2, first["history"], pending, visible_limit=4)
        self.assertEqual([q["number"] for q in second["block"]], [3, 4])
        last = preview(4, second["history"], [{"key": "1", "resume": True}, *pending],
                       replies={"1": {"status": "answered", "text": "OK"}}, visible_limit=1)
        self.assertEqual(last["block"], [first["block"][1]])
        self.assertEqual(last["last"], 4)

    def test_invalid_inputs(self):
        for limit in (0, -1, True, 1.5, "3"):
            with self.assertRaises(ValueError):
                preview(0, [], series(3), visible_limit=limit)
        for override in ({"visual_id": None}, {"visual_id": " "}, {"presentation": "typo"}):
            with self.assertRaises(ValueError):
                preview(0, [], [dict(series(1)[0], **override)])

    def test_prompts_exclude_rubric(self):
        root = Path(__file__).resolve().parents[1]
        raw = json.loads((root / "evals/interview-visual.json").read_text(encoding="utf-8"))["cases"]
        prompts = list(cases())
        self.assertEqual(len(set(x["case"] for x in prompts)), len(raw))
        for prompt, item in zip(prompts, raw, strict=True):
            system, user = prompt["messages"]
            self.assertEqual(user, {"role": "user", "content": item["prompt"]})
            self.assertNotIn(item["check"], system["content"])
            self.assertIn("## How many questions to present", system["content"])
            self.assertIn("## Size and numbering", system["content"])

    def test_independent_visual_cases(self):
        old = list(cases())
        all_cases = old.copy()
        for suite in ("transfer", "control", "check"):
            new = list(cases(suite=suite))
            all_cases.extend(new)
            path = Path(__file__).resolve().parents[1] / f"evals/interview-visual-{suite}.json"
            for case, item in zip(new, json.loads(path.read_text(encoding="utf-8"))["cases"], strict=True):
                self.assertEqual(case["case"], item["id"])
                self.assertEqual(case["messages"], [
                    old[0]["messages"][0], {"role": "user", "content": item["prompt"]},
                ])
                self.assertNotIn(item["check"], case["messages"][0]["content"])
        self.assertEqual(len({x["case"] for x in all_cases}), len(all_cases))
        self.assertEqual(len({x["messages"][1]["content"] for x in all_cases}), len(all_cases))
