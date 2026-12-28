"""Plan views over validated project inputs, independent of evidence and history."""

import subprocess

import yaml

from spydell.testing.selection import select
from spydell.testing.store import load
from tests.test_testing import TestingProject


class Selection(TestingProject):
    def result(self, **args):
        project = self.reader.project
        self.save()
        # Pin the project-owned subset, including the files of an API collection.
        self.plan["pins"] = load(project, self.change, preview=True)["pins"]
        (self.accept / "testing.yaml").write_text(yaml.safe_dump(self.plan))
        return select(project, load(project, self.change), args)

    def test_suite_dedup(self):
        self.catalog["suites"]["quick"] = ["records/retry", "records/retry"]
        self.catalog["environments"]["lab-firefox"] = {"target": "lab"}
        self.plan["checks"]["Q01"]["environments"].append("lab-firefox")
        self.plan["exclusions"] = [
            {"object": "ios", "reason": "web only", "basis": "scope", "revisit": "v2"}
        ]
        result = self.result()
        self.assertEqual(result["total"], 3)
        self.assertEqual(
            [(row["check_id"], row["environment"]) for row in result["obligations"]],
            [
                ("Q01", "lab-chromium"),
                ("Q01", "lab-firefox"),
                ("test_retry_e2e", "lab-chromium"),
            ],
        )
        self.assertEqual(result["exclusions"], self.plan["exclusions"])
        for suite in ("quick", "regression", "release"):
            self.assertIn("suite:" + suite, result["reasons"]["Q01"])
            self.assertEqual(
                self.result(view=suite)["obligations"], result["obligations"]
            )
        self.assertEqual(result["gaps"], [])

    def add_check(self, name, rule, method):
        self.catalog["bindings"][name] = {
            "runner": "local",
            "method": method,
            "test": name,
        }
        self.plan["checks"][name] = {
            "rule": rule,
            "binding": name,
            "stage": "integrated",
            "environments": ["lab-chromium"],
        }
        matrix = self.accept / "spec-matrix.md"
        matrix.write_text(matrix.read_text().replace("Q01 |", f"{name}; Q01 |"))

    def local_rule(self):
        self.catalog["components"]["price"] = {
            "paths": ["price.py"],
            "consumers": "complete",
        }
        self.catalog["rules"]["order/price"] = {
            "components": ["price"],
            "surfaces": ["internal"],
            "risk": "ordinary",
            "reason": "Ошибка округления меняет итог",
            "checks": ["test_price"],
        }
        self.catalog["suites"]["pricing"] = ["order/price"]
        self.add_check("test_price", "order/price", "unit")

    def test_eval_local_rule(self):
        self.local_rule()
        cost = {"basis": "CI #15", "setup": [0, 1], "machine": [1, 2], "retry": [1, 3]}
        self.plan["checks"]["test_price"]["parameters"] = {"cost": cost}
        result = self.result(suite="pricing")
        self.assertEqual([r["method"] for r in result["obligations"]], ["unit"])
        self.assertEqual(result["gaps"], [])
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["cost"], {"test_price": cost})
        self.assertIn("Ошибка округления меняет итог", result["reasons"]["test_price"])
        self.assertEqual(self.result(view="quick", suite="pricing")["total"], 3)
        with self.assertRaisesRegex(ValueError, "suite"):
            self.result(suite="absent")
        with self.assertRaisesRegex(ValueError, "view"):
            self.result(view="pricing")
        cost["retry"] = [5, 2]
        with self.assertRaisesRegex(ValueError, "cost.retry"):
            self.result(view="regression")

    def commit_plan(self):
        self.result()
        for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "base"]):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=QA",
                    "-c",
                    "user.email=qa@example.org",
                    "-c",
                    "commit.gpgsign=false",
                    *args,
                ],
                cwd=self.root,
                check=True,
            )

    def test_impact_gap(self):
        self.local_rule()
        self.catalog["fallback"] = "regression"
        self.commit_plan()
        price = self.root / "price.py"
        price.touch()
        result = self.result(view="change")
        self.assertEqual([r["method"] for r in result["obligations"]], ["unit"])
        self.assertEqual(result["gaps"], [])
        self.assertIsNone(result["fallback"])
        self.assertEqual(result["affected"]["order/price"], ["price.py", "price"])
        union = self.result(base="HEAD", suite="regression")
        self.assertEqual(len(union["obligations"]), 3)
        self.assertIn("change", union["reasons"]["test_price"])
        self.assertNotIn("change", union["reasons"]["Q01"])

        price.unlink()
        self.catalog["components"]["price"]["consumers"] = "partial"
        self.commit_plan()
        price.touch()
        expanded = self.result(view="change")
        self.assertEqual(expanded["gaps"], [{"code": "partial", "component": "price"}])
        self.assertEqual(expanded["fallback"], "regression")
        self.assertIn("fallback:regression", expanded["reasons"]["Q01"])
        self.assertEqual(len(expanded["obligations"]), 3)
        self.assertIn("change", expanded["reasons"]["test_price"])
        price.unlink()
        del self.catalog["fallback"]
        self.commit_plan()
        price.touch()
        no_suite = self.result(view="change")
        self.assertIn({"code": "missing_fallback"}, no_suite["gaps"])
        self.assertEqual(no_suite["total"], 3)
        self.assertEqual(list(no_suite["reasons"]), ["test_price"])

    def test_eval_critical_coverage(self):
        self.local_rule()
        rule = self.catalog["rules"]["records/retry"]
        rule.update(
            surfaces=["user_path", "integration"],
            participants=["api", "db"],
            real=False,
        )
        self.add_check("test_storage", "records/retry", "integration")
        self.add_check("test_retry_rule", "records/retry", "unit")
        self.plan["checks"]["test_storage"]["parameters"] = {
            "detects": "Потерянная запись"
        }
        self.assertIn(
            {"code": "missing_real_integration", "rule": "records/retry"},
            self.result(suite="pricing")["gaps"],
        )
        rule["real"] = True
        result = self.result(suite="regression")
        self.assertEqual(result["gaps"], [])
        self.assertIn("Потерянная запись", result["reasons"]["test_storage"])
        self.assertEqual(
            {r["method"] for r in result["obligations"]},
            {"unit", "e2e", "direct_ui", "integration"},
        )
        self.catalog["bindings"]["retry.flow"]["method"] = "unit"
        self.catalog["bindings"]["retry.card"]["method"] = "e2e"
        self.plan["checks"]["Q01"]["executor"] = "human"
        self.plan["exclusions"] = [
            {
                "object": "records/retry",
                "reason": "нет стенда",
                "basis": "QA-1",
                "revisit": "v2",
            }
        ]
        narrowed = self.result(suite="pricing")
        self.assertEqual(
            {g["code"] for g in narrowed["gaps"]}, {"missing_direct", "missing_e2e"}
        )
        self.assertEqual(narrowed["total"], 5)
        self.assertEqual(len(narrowed["obligations"]), 1)
        rule.update(risk="unknown")
        self.assertIn(
            {"code": "unknown_risk", "rule": "records/retry"},
            self.result(suite="pricing")["gaps"],
        )

    def test_collection_for_the_same_contract(self):
        self.local_rule()
        rule = self.catalog["rules"]["order/price"]
        api = {
            "consumer": "web",
            "provider": "billing",
            "contract": "v1",
            "collection": "price.json",
            "data": "examples.json",
            "environment_template": "lab.json",
        }
        for file in ("price.json", "examples.json", "lab.json", "other.json"):
            (self.root / file).write_text("{}")
        rule.update(api, surfaces=["public_api"])
        expected = {"code": "missing_collection", "rule": "order/price"}
        self.assertIn(expected, self.result(view="release")["gaps"])
        binding = self.catalog["bindings"]["test_price"]
        binding.update(api, method="api_collection")
        self.assertEqual(self.result(view="release")["gaps"], [])
        binding["collection"] = "other.json"
        self.assertIn(expected, self.result()["gaps"])
        binding.update(api, contract="v2")
        self.assertIn(expected, self.result()["gaps"])

    def test_exploration_selects_only_assigned_checks(self):
        self.local_rule()
        self.plan["checks"]["Q01"]["parameters"] = {
            "exploration": {
                "goal": "проверить повтор",
                "minutes": 10,
                "actions": ["retry"],
                "failure_signs": ["дубликат"],
            }
        }
        result = self.result(view="exploration")
        self.assertEqual(list(result["reasons"]), ["Q01"])
        self.assertIn("exploration", result["reasons"]["Q01"])
        self.assertEqual(result["cost"], {"Q01": None})
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["gaps"], [])
        union = self.result(view="exploration", suite="pricing")
        self.assertEqual(list(union["reasons"]), ["Q01", "test_price"])

    def test_incremental_inventory(self):
        for key in ("a", "b", "c"):
            self.catalog["components"][key] = {"paths": [key], "consumers": "complete"}
            rule = "route/" + key
            self.catalog["rules"][rule] = {
                "components": [key],
                "surfaces": ["user_path"],
                "risk": "unknown",
                "cards": ["missing." + key],
                "reason": "Путь не изучен",
            }
            self.catalog["suites"]["release"].append(rule)
        self.commit_plan()
        self.assertEqual(self.result()["gaps"], [])
        (self.root / "a").touch()
        (self.root / "b").touch()
        result = self.result(view="change")
        self.assertEqual(result["required_cards"], ["route/a", "route/b"])
        self.assertEqual(
            {gap["rule"] for gap in result["gaps"]}, {"route/a", "route/b"}
        )
        self.assertIn({"code": "unplanned_rule", "rule": "route/b"}, result["gaps"])
        self.assertEqual(result["obligations"], [])
        self.assertEqual(result["total"], 2)

    def test_change_with_unexplained_boundary_keeps_regression(self):
        self.local_rule()
        self.catalog["fallback"] = "regression"
        self.catalog["rules"]["order/price"].update(
            surfaces=["integration"],
            participants=["checkout", "prices"],
            real="Сравнить сервер по журналу запроса",
        )
        self.catalog["bindings"]["test_price"]["method"] = "integration"
        self.commit_plan()
        (self.root / "price.py").touch()
        result = self.result(view="change")
        self.assertEqual(result["fallback"], "regression")
        self.assertEqual(len(result["obligations"]), 3)
        self.assertIn(
            {"code": "missing_real_integration", "rule": "order/price"}, result["gaps"]
        )
        self.catalog["bindings"]["test_price"]["method"] = "real_integration"
        self.assertEqual(self.result()["gaps"], [])
