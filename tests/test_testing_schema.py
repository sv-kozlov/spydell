from tests.test_testing import TestingProject
from spydell.testing.schema import validate


class SchemaTests(TestingProject):
    def check(self):
        validate(self.plan, self.catalog, {"records.retry": self.card})

    def test_rule_key(self):
        rule = self.catalog["rules"].pop("records/retry")
        for key in [
            "notes/records/retry",
            "retry",
            "a//b",
            "a/../b",
            "/a/b",
            "a/B",
            "a/b/",
        ]:
            with self.subTest(key=key):
                self.catalog["rules"] = {key: rule}
                self.catalog["suites"] = {"release": [key]}
                self.card["source"] = key
                for item in self.plan["checks"].values():
                    item["rule"] = key
                if key == "notes/records/retry":
                    self.check()
                else:
                    with self.assertRaisesRegex(ValueError, "rules"):
                        self.check()

    def test_schema_fields(self):
        q = self.plan["checks"]["Q01"]
        rule = self.catalog["rules"]["records/retry"]
        for obj, field, value in [
            (self.card, "cleanup", "none"),
            (self.card, "preconditions", ["missing"]),
            (self.card, "steps", self.card["steps"] * 2),
            (self.card, "allowed", ["human"]),
            (self.card, "title", True),
            (self.card, "extra", "text"),
            (self.card["steps"][0], "observe", " "),
            (q, "stage", []),
            (q, "binding", "unknown"),
            (q, "environments", ["unknown"]),
            (q, "independent_from", ["missing"]),
            (rule, "risk", "unlikely"),
            (self.catalog["components"]["store"], "paths", ["../private"]),
            (self.catalog["suites"], "release", ["records/missing"]),
            (self.catalog["bindings"]["retry.flow"], "runner", "bad --argument"),
        ]:
            previous = obj.copy()
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                obj[field] = value
                self.check()
            obj.clear()
            obj.update(previous)

    def test_manual(self):
        q = self.plan["checks"]["Q01"]
        del q["binding"]
        q.update(executor="human", method="direct_ui")
        self.check()
        del q["method"]
        with self.assertRaisesRegex(ValueError, "method"):
            self.check()

    def test_execution_cycle(self):
        self.catalog["components"]["store"]["depends_on"] = ["records"]
        self.plan["checks"]["Q01"]["depends_on"] = ["test_retry_e2e"]
        self.check()
        self.plan["checks"]["test_retry_e2e"]["depends_on"] = ["Q01"]
        with self.assertRaisesRegex(ValueError, "depends_on"):
            self.check()
