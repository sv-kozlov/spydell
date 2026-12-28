"""Role-specific views of one validated plan, with no persistent session."""

import json

from spydell.state import Project
from spydell.testing.store import load
from tests.test_testing import TestingProject


class RenderTests(TestingProject):
    def view(self, **args):
        state = load(Project(self.root), self.change)
        from spydell.testing.render import render

        return render(state, dict(operation="render", change=self.change, **args))

    def test_same_card(self):
        self.card["data"] = {"text": "пример для автора"}
        self.plan["checks"]["Q01"]["parameters"] = {"private": "do-not-export"}
        self.save()
        sheet = self.view(case="Q01", recipient="human")
        self.assertIn("markdown", sheet)
        human = sheet["markdown"]
        agent = self.view(case="records.retry", recipient="agent")
        (card,) = agent["cards"]
        self.assertIn("docs/qa/evidence/<run>/", card["test_output"])
        self.assertIn("только отчёт", card["test_output"])
        self.assertIn(card["test_output"], human)
        self.assertEqual(card["check_id"], "Q01")
        self.assertEqual(card["environment"], "lab-chromium")
        self.assertEqual(card["stage"], "integrated")
        self.assertEqual(card["steps"], self.card["steps"])
        self.assertEqual(card["unchecked"], ["save", "retry", "reopen"])
        self.assertEqual(card["data"], self.card["data"])
        for value in [
            "author",
            "empty_author",
            "empty-author",
            "drop-ack",
            "notes-author",
            "lab-chromium",
            "integrated",
            "reset_test_author",
            "reset-author",
            self.card["goal"],
            self.card["stop"],
            "пример для автора",
        ]:
            self.assertIn(value, human)
            self.assertIn(value, json.dumps(card, ensure_ascii=False))
        last = -1
        for step in self.card["steps"]:
            self.assertGreater(human.index(step["action"]), last)
            last = human.index(step["action"])
            for field in step.values():
                self.assertIn(field, human)
        for label in ["Факт", "Доказательство", "Дефект"]:
            self.assertEqual(human.count(label), 3)
        for private in [
            "server/store",
            "specs/",
            "test_retry_e2e",
            "retry.flow",
            "records.retry.card",
            "browser-cases",
            "do-not-export",
        ]:
            self.assertNotIn(private, human + json.dumps(agent))

    def test_manual_assignment_requires_visible_data(self):
        check = self.plan["checks"]["Q01"]
        for executor in ("human", "agent"):
            with self.subTest(executor=executor):
                check.update(executor=executor, parameters={"locale": "do-not-export"})
                self.save()
                with self.assertRaisesRegex(
                    ValueError, r"Q01\.parameters.*case\.data"
                ) as error:
                    self.query("plan")
                self.assertNotIn("do-not-export", str(error.exception))

                check["parameters"] = {
                    "cost": {"basis": "QA", "human": [1, 5]},
                    "detects": "duplicate",
                    "exploration": {
                        "goal": "Check retry",
                        "minutes": 5,
                        "actions": ["retry"],
                        "failure_signs": ["duplicate"],
                    },
                }
                self.card["data"] = {"locale": "ru-RU"}
                self.save()
                result = self.query("render", case="Q01", recipient=executor)
                self.assertIn("ru-RU", json.dumps(result))

    def test_invalid_assignment(self):
        for args in [
            {},
            {"case": "test_retry_e2e"},
            {"case": "missing"},
            {"suite": "missing"},
            {"case": "Q01", "suite": "regression"},
            {"case": "Q01", "recipient": "runner"},
            {"case": "Q01", "limit": 0},
            {"case": "Q01", "previous": "old"},
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.view(**args)
        self.card["allowed"] = ["human"]
        self.plan["checks"]["Q01"]["executor"] = "human"
        self.save()
        self.assertIn("markdown", self.view(case="Q01", recipient="human"))
        for selector in ({"case": "Q01"}, {"suite": "regression"}):
            with self.assertRaisesRegex(ValueError, "recipient"):
                self.view(**selector, recipient="agent")

    def test_offline_parity(self):
        self.plan["checks"]["Q01"]["environments"].append("lab-firefox")
        self.catalog["environments"]["lab-firefox"] = {
            "target": "lab",
            "browser": "firefox",
        }
        self.save()
        args = {
            "suite": "regression",
            "recipient": "agent",
            "session": "qa",
            "limit": 1,
        }
        with self.assertRaisesRegex(ValueError, "session"):
            self.view(suite="regression", recipient="agent", limit=1)
        first = self.view(**args)
        self.assertEqual(self.view(**args), first)
        self.assertEqual(first["remaining"], 1)
        second = self.view(**args, previous=first["version"])
        self.assertEqual(second["remaining"], 0)
        for part, environment in [(first, "lab-chromium"), (second, "lab-firefox")]:
            (card,) = part["cards"]
            self.assertEqual(card["environment"], environment)
            self.assertEqual(card["steps"], self.card["steps"])
        same = dict(args, previous=second["version"])
        self.assertEqual(self.view(**same)["cards"], [])
        self.assertEqual(self.view(**same, restore_context=True), first)
        self.assertEqual(
            self.view(**dict(same, session="other"))["cards"], first["cards"]
        )
        human = self.view(**dict(same, recipient="human"))
        self.assertIn("lab-chromium", human["markdown"])
        self.assertNotIn("lab-firefox", human["markdown"])
        self.assertIn(human["version"], human["markdown"])
        self.assertIn("Осталось карточек — 1", human["markdown"])
        self.card["stop"] = "Сразу остановиться"
        self.save()
        self.assertEqual(self.view(**same)["cards"][0]["stop"], self.card["stop"])

    def test_eval_exploration(self):
        charter = {
            "goal": "Проверить понятность возврата к записи",
            "minutes": 5,
            "actions": ["reopen"],
            "failure_signs": ["После возврата виден пустой редактор"],
        }
        self.plan["checks"]["Q01"]["parameters"] = {"exploration": charter}
        self.save()
        (card,) = self.view(case="Q01", recipient="agent")["cards"]
        sheet = self.view(case="Q01", recipient="human")["markdown"]
        for key, value in charter.items():
            self.assertEqual(card["exploration"][key], value)
        for label in [
            charter["goal"],
            "5 мин",
            "reopen",
            charter["failure_signs"][0],
            "Факты",
            "Гипотезы",
            "кандидат для регрессии",
        ]:
            self.assertIn(label, sheet)
        self.assertIn("кандидат для регрессии", card["exploration"]["report"])
        for bad in [{"minutes": True}, {"actions": ["other"]}, {"failure_signs": []}]:
            self.plan["checks"]["Q01"]["parameters"]["exploration"] = dict(
                charter, **bad
            )
            self.save()
            with (
                self.subTest(bad=bad),
                self.assertRaisesRegex(ValueError, "Q01.parameters.exploration"),
            ):
                self.view(case="Q01", recipient="agent")
