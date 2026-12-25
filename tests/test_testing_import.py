import json
from tests.test_testing_history import HistoryProject
from spydell.testing.history import history


class ImportFormats(HistoryProject):
    def send(self, value, fmt="junit", path="facts"):
        (self.root / path).write_text(value)
        return self.reader.call(
            "test_record",
            dict(
                change=self.change,
                operation="import",
                revision=self.run_doc["revision"],
                build=self.build,
                source="ci",
                path=path,
                format=fmt,
                environment="lab-chromium",
                run_id="ci-run",
            ),
        )

    def test_junit(self):
        report = '<testsuite name="records"><testcase classname="retry" name="e2e"/></testsuite>'
        self.assertEqual(self.send(report)["attempts"], 1)
        self.assertEqual(self.send(report)["result"], "duplicate")
        self.assertEqual(
            history(self.reader.project, self.query())[0]["doc"]["attempts"][0]["test"],
            "records.retry.e2e",
        )
        self.assertEqual(
            self.send(report.replace("/>", "><failure/></testcase>"))["result"],
            "conflict",
        )

    def test_ambiguous(self):
        row = '<testcase classname="retry" name="e2e"/>'
        for value in [
            row + row,
            "<error/>",
            '<testcase name="unknown"/>',
            '<testcase name="retry.e2e"><skipped/></testcase>',
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.send('<testsuite name="records">' + value + "</testsuite>")

    def test_named(self):
        with self.assertRaises(ValueError):
            self.send('{"total":1}', "named")
        value = json.dumps({"exit": 0, "results": {"records.retry.e2e": "pass"}})
        self.assertEqual(self.send(value, "named")["attempts"], 1)

    def test_nested_totals(self):
        for xml in (
            '<testsuites><testsuite name="records" tests="2" errors="1"><testcase classname="retry" name="e2e"/></testsuite></testsuites>',
            '<testsuite name="records"><testcase classname="retry" name="e2e" status="notrun"/></testsuite>',
        ):
            with self.assertRaises(ValueError):
                self.send(xml)

    def test_delivery_path(self):
        self.catalog["bindings"]["retry.flow"]["test"] = "records.retry.e2e[offline]"
        self.save()
        self.run_doc["revision"] = self.query()["revision"]
        report = '<testsuite name="records"><testcase classname="retry" name="e2e[offline]"/></testsuite>'
        self.assertEqual(self.send(report)["result"], "stored")
        self.assertEqual(self.send(report, path="alternate")["result"], "duplicate")

    def test_junit_metadata(self):
        from spydell.testing.store import load
        from spydell.testing.evidence import summarize

        params = {"detects": "lost save", "cost": {"basis": "CI", "wait": [1, 2]}}
        key = self.run_doc["attempts"][0]["check_id"]
        self.plan["checks"][key]["parameters"] = params
        self.save()
        self.run_doc["revision"] = self.query()["revision"]
        self.send(
            '<testsuite name="records"><testcase classname="retry" name="e2e"/></testsuite>'
        )
        state = load(self.reader.project, self.change)
        runs = history(self.reader.project, state)
        runs[0]["trusted"] = True

        def result():
            return next(
                r
                for r in summarize(state, runs, self.build)["obligations"]
                if r["check_id"] == key
            )

        self.assertEqual(result()["status"], "passed")
        state["plan"]["checks"][key]["parameters"]["locale"] = "ru"
        self.assertEqual(result()["reason"], "wrong_parameters")
