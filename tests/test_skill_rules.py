"""Контрольные диалоги REQ1. Два локальных прогноза без доступа к ответам навыка."""
import json
import re
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
INPUTS = json.loads((ROOT / "evals/test-design/rules/inputs.json").read_text(encoding="utf-8"))


def replay(first, second):
    """Каждый идентификатор возвращает результат первой записи."""
    saved = {}
    for action in (first, second):
        saved.setdefault(action["id"], action["text"])
    return list(saved.values())


def update(first, second):
    """Повторное сохранение заменяет данные по тому же идентификатору."""
    return list({action["id"]: action["text"] for action in (first, second)}.values())


def skill(name):
    return (ROOT / f"skills/spydell-{name}/SKILL.md").read_text(encoding="utf-8")


class SkillRules(unittest.TestCase):
    def test_eval_distinct_intent(self):
        first = INPUTS["first"]
        actions = INPUTS["eval_distinct_intent"]
        pair = [actions["retry"], actions["create"]]
        self.assertEqual([x["text"] for x in pair], [first["text"]] * 2)
        for predict in (replay, update):
            self.assertEqual([len(predict(first, x)) for x in pair], [1, 2])

        always_create = [len([first, x]) for x in pair]
        merge_text = [len({first["text"], x["text"]}) for x in pair]
        self.assertEqual(always_create, [2, 2])
        self.assertEqual(merge_text, [1, 1])

        form = skill("grilling")
        self.assertIn("## Испытание правила", form)
        self.assertIn("spydell-grilling/SKILL.md#испытание-правила", skill("spec"))
        for case, good, bad in (("Повтор", 1, 2), ("Новое намерение", 2, 1)):
            with self.subTest(case=case):
                self.assertRegex(form, rf"\| {case} \|[^|]+\| {good} [^|]+\| {bad} [^|]+\|")

    def test_eval_ambiguous_rule(self):
        first, changed = INPUTS["first"], INPUTS["eval_ambiguous_rule"]
        self.assertEqual(changed["id"], first["id"])
        self.assertEqual(replay(first, changed), ["Встреча"])
        self.assertEqual(update(first, changed), ["Перенос"])
        for independent in INPUTS["eval_distinct_intent"].values():
            self.assertEqual(replay(first, independent), update(first, independent))

        self.assertIn("spydell-grilling/SKILL.md#испытание-правила", skill("interviewer"))
        question = next(line for line in skill("interviewer").splitlines()
                        if "Встреча" in line and "Перенос" in line)
        self.assertEqual(question.count("?"), 1)
        self.assertNotRegex(question, r"код|ошибк|\d{3}")
        self.assertIn("только спорную ветку", skill("grilling"))

    def test_eval_boundary_mutation(self):
        case = INPUTS["eval_boundary_mutation"]
        self.assertEqual(case["owner"], "Допускаю не более десяти элементов.")
        probes = case["examples"]
        self.assertEqual([x <= 10 for x in probes], [True, False])
        self.assertEqual([x < 10 for x in probes], [True, False])
        rule = skill("grilling")
        self.assertIn("менее десяти", rule)
        boundary = int(re.search(r"При (\d+) элементах", rule)[1])
        self.assertLessEqual(boundary, 10)
        self.assertFalse(boundary < 10)
