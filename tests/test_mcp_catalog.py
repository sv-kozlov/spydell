"""Workflow discovery through ask, independent of subject execution."""

import unittest
from unittest.mock import Mock
from spydell.mcp_adapter import dispatch, resolve
from spydell.mcp_catalog import REGISTRY


class Catalog(unittest.TestCase):
    def setUp(self):
        from spydell.state import Project
        from pathlib import Path

        self.reader = Mock(project=Project(Path.cwd()))

    def lookup(self, **args):
        data = dispatch(self.reader, "ask", dict(source="catalog", **args))
        self.reader.call.assert_not_called()
        return data

    def test_category_filter(self):
        rows = self.lookup(stage="explore", step="interview")["items"]
        self.assertEqual(
            [x["operation"] for x in rows],
            ["question_plan", "questions", "show_interview"],
        )
        self.assertEqual([x["effect"] for x in rows], ["read", "write", "display"])
        self.assertFalse(any("schema" in x for x in rows))

    def test_ambiguous_step(self):
        data = self.lookup(step="recovery")
        self.assertEqual([x["stage"] for x in data["items"]], ["update", "verify"])
        self.assertTrue(all("operation" not in x for x in data["items"]))
        with self.assertRaisesRegex(ValueError, "invalid_arguments"):
            self.lookup(operation="readiness", stage="explore")

    def test_stage_overlap(self):
        def row(stage, step):
            return next(
                x
                for x in self.lookup(stage=stage, step=step)["items"]
                if x["operation"] == "dependencies"
            )

        self.assertEqual(row("plan", "queue"), row("implement", "readiness"))

    def test_operation_detail(self):
        for phrase in ("сохранить протокол тестирования", "save test report"):
            found = self.lookup(question=phrase)
            self.assertEqual(
                {item["operation"] for item in found["items"]},
                {"test.publish", "test.publish_preview"},
            )
        detail = self.lookup(operation="test.publish_preview")
        self.assertNotIn("expected", detail["schema"]["properties"])
        for key in REGISTRY:
            with self.subTest(key=key):
                item = self.lookup(operation=key)
                self.assertEqual(resolve(item["tool"], item["example"])[0], key)

    def test_bound_cursor(self):
        page = self.lookup(stage="verify", limit=2)
        self.assertFalse(page["page_complete"])
        self.assertEqual(len(page["items"]), 2)
        nxt = self.lookup(stage="verify", limit=2, cursor=page["cursor"])
        self.assertNotEqual(nxt["items"], page["items"])
        with self.assertRaisesRegex(ValueError, "stale_cursor"):
            self.lookup(stage="plan", limit=2, cursor=page["cursor"])

    def test_examples_keep_explicit_change_without_project_io(self):
        change = "current-package"
        for key in REGISTRY:
            with self.subTest(key=key):
                item = self.lookup(operation=key, change=change)
                _, entry, args = resolve(item["tool"], item["example"])
                if "change" in entry.schema["properties"]:
                    self.assertEqual(args["change"], change)
                if key in ("resource", "resource_edit", "resources.preview", "resources.apply", "bundle.create"):
                    records = args["resources"] if "resources" in args else [args["resource"]]
                    self.assertEqual(records[0]["path"], f"openspec/changes/{change}/tasks.md")
                if key.startswith("move."):
                    self.assertEqual(args["request"]["change"], change)
                    for field in ("source", "destination"):
                        self.assertIn(f"/{change}/", args["request"][field])
        self.assertEqual(self.lookup(operation="coverage")["example"]["arguments"]["change"], "records")
        for invalid in ("archive", "../other", "two packages"):
            with self.assertRaisesRegex(ValueError, "invalid_arguments"):
                self.lookup(operation="resource", change=invalid)

    def test_catalog_goals(self):
        for question, key in [
            ("Что мешает приёмке?", "summary"),
            ("почему не прошла приемка сборки", "summary"),
            ("Why is the build blocked?", "summary"),
            ("почему задача заблокирована", "readiness"),
            ("как отметить задачу выполненной", "task.complete"),
            ("добавить сразу несколько задач", "bundle.create"),
            ("create multiple QA cases", "bundle.create"),
            ("проверить покрытие требований", "coverage"),
            ("матрица спецификаций требований и проверок", "matrix"),
            ("отчёт QA", "report"),
        ]:
            with self.subTest(question=question):
                rows = self.lookup(question=question, change="active-plan")["items"]
                self.assertEqual([r["operation"] for r in rows], [key])
                self.assertEqual(rows[0]["example"]["arguments"]["change"], "active-plan")
        self.assertEqual(self.lookup(question="не")["items"], [])
        self.assertNotIn("summary", [r["operation"] for r in self.lookup(
            question="Что мешает приёмке?", stage="explore")["items"]])

    def test_catalog_explains_non_operations(self):
        result = self.lookup(question="task_draft migration unnumbered tasks")
        self.assertEqual([item["operation"] for item in result["items"]], ["next"])
        self.assertIn("task_draft", result["hint"])
        for question in ("record answer to interview question", "answer", "decision", "записать ответ на вопрос"):
            result = self.lookup(question=question)
            self.assertEqual(result["items"], [])
            self.assertIn("spydell-grilling", result["hint"])

    def test_examples_reach_subject_handlers(self):
        from spydell import api, interview
        from tests.test_testing_publish import AcceptanceProject

        for key in REGISTRY:
            item = self.lookup(operation=key)
            _, entry, args = resolve(item["tool"], item["example"])
            if key == interview.NAME:
                self.assertEqual(interview.show(args).structuredContent["interview"], args)
            if entry.handler in api.SCHEMAS:
                if entry.operation:
                    args["operation"] = entry.operation
                api.validate(entry.handler, args)
        fixture = AcceptanceProject()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()

        def execute(key, **bound):
            sample = self.lookup(operation=key)["example"]
            sample["arguments"].update(bound)
            _, entry, args = resolve("execute", sample)
            return fixture.reader.call(
                entry.handler, {**args, "operation": entry.operation}
            )

        with self.subTest(operation="test.render"):
            self.assertIn("cards", execute("test.render"))
        with self.subTest(operation="test.publish_preview"):
            preview = execute(
                "test.publish_preview", revision=fixture.state["revision"]
            )
            self.assertFalse(fixture.file.exists())
            execute(
                "test.publish",
                revision=fixture.state["revision"],
                expected=preview["expected"],
            )
            self.assertTrue(fixture.file.exists())

    def test_resource_examples_reach_subject_handlers(self):
        from tests.test_relocate import RelocateTests

        fixture = RelocateTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()

        def execute(key, **bound):
            sample = self.lookup(operation=key)["example"]
            sample["arguments"].update(bound)
            _, entry, args = resolve("execute", sample)
            if entry.operation:
                args["operation"] = entry.operation
            return fixture.reader.call(entry.handler, args)

        with self.subTest(operation="move.preview"):
            preview = execute("move.preview")
            self.assertTrue(
                execute("move.apply", version=preview["version"])["applied"]
            )
        with self.subTest(operation="resource"):
            self.assertTrue(execute("resource")["created"])
            self.assertTrue(execute("resource_edit")["revision"])
        with self.subTest(operation="ids.compare"):
            self.assertTrue(execute("ids.compare")["complete"])

    def test_filters_and_steps_match_dispatch(self):
        for arguments in [{}, dict(operation="readiness", question="extra")]:
            with self.assertRaisesRegex(ValueError, "invalid_arguments"):
                resolve("ask", dict(source="catalog", **arguments))
        with self.assertRaisesRegex(ValueError, "invalid_arguments"):
            resolve(
                "execute",
                dict(
                    operation="handoff",
                    arguments=dict(
                        action="plan", step="checks", change="records", task="1.2"
                    ),
                ),
            )
        self.assertEqual(len(self.lookup(stage="verify", limit=2.0)["items"]), 2)

    def test_corrective_hints(self):
        for key in ("readiness", "dependencies", "action"):
            detail = self.lookup(operation=key)
            self.assertIn(
                "must match task",
                detail["schema"]["properties"]["proposed"]["description"],
            )
            args = dict(change="records", task="1.1", proposed="1.2")
            if key == "action":
                args["action"] = "implement"
            with self.assertRaisesRegex(ValueError, "must match task"):
                dispatch(self.reader, "execute", dict(operation=key, arguments=args))
        with self.assertRaisesRegex(ValueError, "without stage or step"):
            self.lookup(operation="readiness", stage="explore")
        self.reader.call.assert_not_called()
