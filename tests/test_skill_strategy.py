"""Проверка ссылок и учебных планов REQ3. Без модели и реальных стендов."""

import re
import unittest
from collections import namedtuple
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
REFS = SKILLS / "spydell/references"
GUIDE = REFS / "test-strategy.md"
CASES = ROOT / "evals/test-design/strategy"
Check = namedtuple("Check", "defect setup owner preparation repeat expected")


class StrategyTests(unittest.TestCase):
    def test_preparation_and_review_share_one_guide(self):
        for source in (REFS / "preparation.md", SKILLS / "spydell-spec-review/SKILL.md"):
            with self.subTest(source=source.name):
                links = re.findall(r"\]\(([^)#]+\.md)(?:#[^)]+)?\)", source.read_text())
                self.assertIn(GUIDE, [(source.parent / link).resolve() for link in links])
                self.assertTrue(GUIDE.is_file())

    def plan(self, check):
        path = CASES / f"{check}.md"
        self.assertTrue(path.is_file(), check)
        lines = [line for line in path.read_text().splitlines() if line.startswith("|")]
        columns = {
            "ID": "ID", "Какой дефект обнаружит": "Defect detected",
            "Граница, данные и действие": "Boundary, data and action",
            "Исполнитель": "Who runs it", "Подготовка": "Setup", "Повтор": "Repeat",
            "Наблюдаемый критерий": "Observable criterion",
        }
        header = [columns[cell.strip()] for cell in lines[0].strip("|").split("|")]
        self.assertIn("| " + " | ".join(header) + " |", GUIDE.read_text())
        plan = {}
        for line in lines[2:]:
            fields = [cell.strip() for cell in line.strip("|").split("|")]
            self.assertTrue(all(fields), line)
            check_id, defect, setup, owner, preparation, repeat, expected = fields
            self.assertNotIn(check_id, plan)
            plan[check_id] = Check(defect, setup, owner, int(preparation), int(repeat), expected)
        return plan

    def test_eval_critical_coverage(self):
        plan = self.plan("eval_critical_coverage")
        self.assertCountEqual(plan, ["test_rule", "test_storage", "test_retry_e2e", "Q01"])
        self.assertEqual(len({row.defect for row in plan.values()}), 4)
        self.assertIn("PostgreSQL", plan["test_storage"].setup)
        self.assertIn("ответ", plan["test_retry_e2e"].setup)
        self.assertIn("браузер", plan["Q01"].setup)
        guide = GUIDE.read_text()
        self.assertRegex(guide, r"integration point.+real participant")
        self.assertRegex(guide, r"critical path or risky integration point.+automated E2E.+recovery")
        self.assertRegex(guide, r"separate direct run.+using the QA card")

    def test_eval_local_rule(self):
        plan = self.plan("eval_local_rule")
        self.assertCountEqual(plan, ["test_round", "test_totals", "project_checks"])
        self.assertIn("2,5", plan["test_round"].setup)
        self.assertEqual("2 и 4", plan["test_round"].expected)
        halves = [2.5, 2.5]
        wrong = round(sum(halves))
        correct = sum(map(round, halves))
        self.assertEqual(f"{correct} вместо {wrong}", plan["test_totals"].expected)
        self.assertIn("mandatory project checks", GUIDE.read_text())

    def test_eval_plan_cost(self):
        plan = self.plan("eval_plan_cost")
        self.assertCountEqual(plan, ["test_limit", "test_queue"])
        self.assertIn("producer-2", plan["test_queue"].setup)
        self.assertIn("queue-3", plan["test_queue"].setup)
        self.assertEqual(sum(row.preparation for row in plan.values()), 28)
        self.assertEqual(sum(row.repeat for row in plan.values()), 5)
        source = (CASES / "eval_plan_cost.md").read_text()
        self.assertIn("](#strategy-r3)", source)
        self.assertIn("## Strategy R3", source)

    def test_eval_diff_expansion(self):
        before = self.plan("eval_plan_cost")
        after = self.plan("eval_diff_expansion")
        self.assertEqual(after.keys() - before.keys(), {"test_replay"})
        self.assertTrue(before.items() <= after.items())
        self.assertIn("pack", after["test_replay"].setup)
        self.assertIn("D4", (CASES / "eval_plan_cost.md").read_text())
        self.assertIn("пересматривает D4", (CASES / "eval_diff_expansion.md").read_text())
        self.assertRegex(GUIDE.read_text(), r"exception.+basis for the decision and condition for reconsideration")
