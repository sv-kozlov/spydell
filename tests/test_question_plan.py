import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evals.interview_display import cases, review
from evals.interview_parameters import differences, examples
from skills.spydell.scripts.questions import plan, preview
from spydell.core import Reader
from spydell.state import Project

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/spydell/scripts/questions.py"


class QuestionPlan(unittest.TestCase):
    def test_sizes_and_cli_parity(self):
        groups = [{"count": 3, "difficulty": "simple", "presentation": "shared", "visual_id": "a"},
                  {"count": 4, "difficulty": "medium", "presentation": "shared", "visual_id": "b"}]
        data = {"groups": groups, "visible_limit": 5}
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp, input=json.dumps(data),
                                    capture_output=True, text=True, check=True)
            out = Reader(Project(Path(tmp))).call("execute", {"operation": "question_plan", "plan": data})
            self.assertEqual(out, {"sizes": [3, 4], "answer": "3, 4"})
            self.assertEqual(out, json.loads(result.stdout))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_every_size_before_assigning_numbers(self):
        groups = [{"count": 12, "difficulty": "simple"}, {"difficulty": "complex"}]
        pending = [dict(key=str(i), topic="data", text="?", difficulty="simple" if i < 12 else "complex")
                   for i in range(13)]
        out = preview(11, [], pending)
        self.assertEqual(out["sizes"], [10, 3])
        self.assertEqual(out["sizes"], plan({"groups": groups})["sizes"])
        self.assertEqual(out["last"], 21)
        self.assertEqual(out["history"], out["block"])
        self.assertEqual(preview(0, [], [])["sizes"], [])
        self.assertEqual(plan({"groups": [dict(groups[0], limit=5)]})["sizes"], [4, 4, 4])

    def test_resume_on_another_channel(self):
        history = [dict(key=str(n), number=n, topic="orders", text="?", difficulty="medium",
                        presentation="shared", visual_id="v") for n in (1, 2)]
        pending = [dict(key=q["key"], resume=True, presentation="voice") for q in history]
        out = preview(2, history, pending)
        self.assertEqual(out["sizes"], [1, 1])
        self.assertEqual(out["last"], 2)
        self.assertEqual(out["history"], history)
        self.assertEqual(out["block"][0]["number"], 1)
        self.assertNotIn("visual_id", out["block"][0])

    def test_boundaries_without_presentation(self):
        group = {"count": 5, "difficulty": "simple"}
        groups = [group, dict(group, break_before=True, limit=3)]
        self.assertEqual(plan({"groups": groups})["sizes"], [5, 3, 2])
        with self.assertRaises(ValueError):
            plan({"groups": [dict(group, break_before="false")]})

    def test_user_limit_and_capacity(self):
        group = {"count": 11, "difficulty": "simple"}
        for visible, limit in ((5, 4), (4, 5)):
            self.assertEqual(plan({"groups": [group], "visible_limit": visible, "limit": limit})["sizes"],
                             [4, 4, 3])
        with self.assertRaises(ValueError):
            plan({"groups": [group], "limit": "4"})

    def test_boundaries_report_actual_joins_without_forcing_breaks(self):
        group = {"count": 2, "difficulty": "simple"}
        groups = [group, dict(group, difficulty="medium"), group, dict(group, break_before=True)]
        self.assertEqual(plan({"groups": groups, "visible_limit": 4}),
                         {"sizes": [3, 3, 2], "answer": "3, 3, 2", "joined_before": [2, 3]})
        self.assertEqual(plan({"groups": groups, "visible_limit": 2}), {"sizes": [2, 2, 2, 2], "answer": "2, 2, 2, 2"})
        self.assertEqual(plan({"groups": [dict(group, presentation="voice", visual_id="v")]}),
                         {"sizes": [1, 1], "answer": "1, 1", "ignored_visual_id": [1]})

    def test_parameter_fixtures_and_equivalent_inputs(self):
        for row in examples():
            with self.subTest(case=row["id"]):
                self.assertEqual(plan(row["plan"])["sizes"], row["sizes"])
                self.assertEqual(differences(row["plan"], row["plan"]), [])
        group = {"count": 2, "difficulty": "simple", "presentation": "shared", "visual_id": "a"}
        reference = {"groups": [group, dict(group, visual_id="b"), group], "limit": 4}
        other = dict(group, count=1, visual_id="left", limit=4)
        actual = {"groups": [other, other, dict(other, count=2, visual_id="right"), other, other]}
        self.assertEqual(differences(reference, actual), [])
        changed = {"groups": [*actual["groups"][:-1], dict(other, visual_id="third")]}
        self.assertEqual(differences(reference, changed), ["material"])
        self.assertEqual(differences(reference, dict(reference, visible_limit=4)), ["visible_limit"])

    def test_common_presentation(self):
        groups = [dict(count=3, difficulty="simple"), dict(count=4, difficulty="medium")]
        shared = dict(presentation="shared", visual_id="v", groups=groups)
        self.assertEqual(plan(shared), {"sizes": [4, 3], "answer": "4, 3", "joined_before": [2]})
        explicit = {"groups": [dict(g, presentation="shared", visual_id="v") for g in groups]}
        self.assertEqual(differences(explicit, shared), [])
        self.assertEqual(plan({"presentation": "shared", "groups": [
            dict(g, visual_id=str(i)) for i, g in enumerate(groups)]}), {"sizes": [3, 4], "answer": "3, 4"})
        self.assertEqual(plan(dict(groups=groups, presentation="voice"))["sizes"], [1] * 7)
        for override in (dict(presentation="text"), dict(visual_id="other")):
            with self.assertRaisesRegex(ValueError, "Группа 2"):
                plan(dict(shared, groups=[groups[0], dict(groups[1], **override)]))
        for bad in (dict(presentation="voice"), dict(visual_id="v", groups=groups),
                    dict(presentation="shared", groups=groups)):
            with self.assertRaises(ValueError):
                plan(bad)

    def test_answer_text_and_raw_output(self):
        rows = json.loads((ROOT / "evals/interview-answer.json").read_text(encoding="utf-8"))
        for row in rows:
            with self.subTest(case=row["id"]):
                result = plan(row["plan"])
                self.assertEqual(result["sizes"], row["sizes"])
                self.assertEqual(result["answer"], ", ".join(map(str, row["sizes"])))
        data = {"presentation": "voice", "groups": [{"difficulty": "simple", "count": 35}]}
        cli = [sys.executable, "-m", "spydell", "check", "question_plan", "--answer", "--plan"]
        for command, stdin in (([*cli, json.dumps(data)], None),
                               ([sys.executable, str(SCRIPT), "--answer"], json.dumps(data))):
            proc = subprocess.run(command, cwd=ROOT, input=stdin, check=True, text=True, capture_output=True)
            self.assertEqual(proc.stdout, ", ".join(["1"] * 35) + "\n")
        mixed = dict(data, checks=[{"expected": ["x"], "actual": []}])
        self.assertNotIn("answer", plan(mixed))
        for command in ([*cli, json.dumps(mixed)], [*cli, '{"groups":[]}'],
                        [sys.executable, "-m", "spydell", "check", "next", "--answer"]):
            proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, "")

    def test_compare_steps_and_sets(self):
        expected = ["start", ["p", "q"], "finish"]
        actuals = [["start", ["q", "p"], "finish"], ["start", "p", "q", "finish"],
                   ["start", ["p", "q"], "extra"], ["start", ["p", "p", "q"], "finish"], []]
        result = plan({"checks": [{"expected": expected, "actual": a} for a in actuals]})["checks"]
        self.assertEqual([x["first_difference"] for x in result], [None, 2, 3, 2, 1])
        self.assertEqual([x["matches"] for x in result], [True, False, False, False, False])
        self.assertEqual(result[1]["missing"], [])
        self.assertEqual(result[2]["missing"], ["finish"])
        self.assertEqual(result[2]["extra"], ["extra"])
        self.assertEqual(result[3]["extra"], ["p"])
        self.assertEqual(result[4]["missing"], ["start", "p", "q", "finish"])

    def test_review_marks_attribution_and_unverified_certainty_without_certifying(self):
        draft = "Павел отмечает, что бумага помогает. Данные не утекают, защита не потребуется."
        data = {"review": {"draft": draft}}
        result = plan(data)["review"]
        self.assertEqual(result["scope"], "lexical_only")
        self.assertEqual([(x["kind"], x["text"]) for x in result["signals"]], [
            ("attribution", "Павел отмечает"), ("certainty", "не утекают"),
            ("certainty", "не потребуется")])
        for signal in result["signals"]:
            self.assertEqual(draft[signal["start"]:signal["end"]], signal["text"])
        self.assertEqual(plan({"review": {"draft": "Всё полностью защищено."}})["review"]["signals"], [])
        with tempfile.TemporaryDirectory() as tmp:
            out = Reader(Project(Path(tmp))).call("execute", {"operation": "question_plan", "plan": data})
            self.assertEqual(out, {"review": result})
            cli = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp, input=json.dumps(data),
                                 capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(cli.stdout), out)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_review_rejects_empty_large_and_unexpected_data(self):
        for bad in ({}, {"draft": " "}, {"draft": "a" * 20001},
                    {"draft": "valid", "source": "not accepted"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                plan({"review": bad})

    def test_review_marks_indirect_attribution_and_more_guarantees(self):
        draft = ("Слова Павла о бумаге. Павел приводит довод. "
                 "Список не создаёт обязательств, данные не покидают круг. "
                 "Согласия не нужны; идентификация исключена.")
        signals = plan({"review": {"draft": draft}})["review"]["signals"]
        self.assertEqual([x["text"] for x in signals], [
            "Слова Павла", "Павел приводит", "не создаёт", "не покидают", "не нужны", "исключена"])

    def test_review_limits_signals_without_hiding_truncation(self):
        result = plan({"review": {"draft": "не нужны " * 70}})["review"]
        self.assertEqual(len(result["signals"]), 50)
        self.assertTrue(result["truncated"])
        self.assertNotIn("truncated", plan({"review": {"draft": "не нужны"}})["review"])

    def test_srgb(self):
        white = "#FFFFFF"
        ratios = plan({"colors": [[white, "#000000"], [white, white], [white, "#777777"],
                                  ["#777777", white], ["#767676", white]]})["contrast"]
        self.assertEqual(ratios[:2], [21, 1])
        self.assertAlmostEqual(ratios[2], 4.478089453577215)
        self.assertEqual(ratios[2], ratios[3])
        self.assertGreater(ratios[4], 4.5)

    def test_reject_ambiguous_or_malformed_inputs(self):
        group = {"difficulty": "medium"}
        for data in ({}, {"colors": []}, {"checks": [None]}, {"visible_limit": 4},
                     {"colors": [["#FFF", "#000000"]]}, {"groups": []}, {"groups": [None]},
                     {"checks": [{"expected": ["x"], "actual": [[]]}]},
                     {"checks": [{"expected": ["a"], "actual": [42]}]},
                     {"groups": [group], "visible_limit": False},
                     {"groups": [dict(group, presentation="shared")]},
                     {"groups": [dict(group, count=10001)]}, {"groups": [dict(group, count=-1)]},
                     {"groups": [dict(group, count=True)]}, {"groups": [dict(group, limit=0)]},
                     {"groups": [dict(group, size=6)]}, {"groups": [dict(group, difficulty="typo")]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                plan(data)
        reader = Reader(Project(ROOT))
        for args in ({"operation": "question_plan"}, {"operation": "next", "plan": {}},
                     {"operation": "question_plan", "plan": {"groups": [group]}, "paths": ["map.md"]}):
            with self.assertRaises(ValueError):
                reader.call("execute", args)

    def test_only_source_and_draft(self):
        inputs = list(cases())
        data = json.loads((ROOT / "evals/interview-display.json").read_text(encoding="utf-8"))
        self.assertEqual(len(inputs), 2 * (len(data["planning"]) + len(data["review"])))
        for row in data["review"]:
            for variant in ("flawed", "valid"):
                system, user = review(row["prompt"], row[variant])
                self.assertNotIn(row["check"], system["content"])
                self.assertNotIn("## Attention and tone", system["content"])
                self.assertEqual(json.loads(user["content"]), {"задание": row["prompt"], "черновик": row[variant]})
