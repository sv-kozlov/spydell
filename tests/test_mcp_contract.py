"""Public operation names and wire validation, independently of CLI routing."""

import unittest
from unittest.mock import Mock

from spydell.mcp_adapter import dispatch


class Registry(unittest.TestCase):
    def test_execute_envelope_diagnostics(self):
        from spydell.mcp_adapter import RequestError, resolve
        from spydell.mcp_catalog import REGISTRY

        valid = dict(operation="readiness", arguments={"change": "records", "task": "1.2"})
        for field, value in (("contract", 1), ("contract", ""), ("extra", "hidden"), ("arguments", None)):
            with self.subTest(field=field), self.assertRaises(RequestError) as error:
                resolve("execute", dict(valid, **{field: value}))
            detail = error.exception.detail
            self.assertEqual(detail["operation"], "readiness")
            self.assertEqual(detail["field"], field)
            self.assertIn(field, detail["hint"])
            self.assertNotIn("hidden", str(detail))
        fixed = dict(valid, contract=REGISTRY["readiness"].version)
        self.assertEqual(resolve("execute", fixed)[0], "readiness")

    def test_integer_arguments_follow_json_schema(self):
        from spydell.mcp_adapter import resolve
        from spydell.mcp_discovery import example

        request = example("test.render")
        request["arguments"]["limit"] = 2.0
        _, _, args = resolve("execute", request)
        self.assertIs(type(args["limit"]), int)
        self.assertIs(type(request["arguments"]["limit"]), float)
        for limit in (2.5, True):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "invalid_arguments"):
                resolve("execute", dict(request, arguments=dict(args, limit=limit)))
        nested = example("question_plan")
        nested["arguments"]["plan"]["groups"][0]["count"] = 2.0
        _, _, plan = resolve("execute", nested)
        self.assertIs(type(plan["plan"]["groups"][0]["count"]), int)
        self.assertIs(type(nested["arguments"]["plan"]["groups"][0]["count"]), float)

    def test_inventory(self):
        from spydell.mcp_catalog import REGISTRY

        self.assertEqual(len(REGISTRY), 53)
        self.assertEqual(sum(op.tool == "execute" for op in REGISTRY.values()), 49)
        self.assertEqual(len({(v.handler, v.operation) for v in REGISTRY.values()}), 53)
        self.assertEqual(
            set(op.tool for op in REGISTRY.values()),
            {"ask", "execute", "test_run", "show_interview"},
        )

    def test_invalid_arguments(self):
        reader = Mock()
        for key, args, version, code in [
            ("test_run", {}, None, "unknown_operation"),
            ("unknown", {}, None, "unknown_operation"),
            (
                "test.sync_preview",
                {"change": "records", "operation": "sync"},
                None,
                "invalid_arguments",
            ),
            ("question_plan", {"plan": {"checks": "bad"}}, None, "invalid_arguments"),
            ("readiness", {"change": "records", "task": 1}, None, "invalid_arguments"),
            ("readiness", {"change": "records"}, "old", "contract_changed"),
            (
                "resource_edit",
                {"change": "records", "resource": {"kind": "task", "path": "x"}},
                None,
                "invalid_arguments",
            ),
        ]:
            with self.subTest(key=key):
                query = dict(operation=key, arguments=args)
                if version:
                    query["contract"] = version
                with self.assertRaisesRegex(ValueError, code):
                    dispatch(reader, "execute", query)
        reader.call.assert_not_called()

    def test_cli_subject_schemas_survive_projection(self):
        from spydell.api import SCHEMAS, TEST_OPERATIONS
        from spydell.mcp_catalog import REGISTRY

        expected = {
            (name, None)
            for name in SCHEMAS.keys() - TEST_OPERATIONS.keys() - {"execute"}
        }
        expected.add(("show_interview", None))
        for name in (*TEST_OPERATIONS, "execute"):
            for op in SCHEMAS[name]["properties"]["operation"]["enum"]:
                expected.add((name, op))
        projected = {
            (v.handler, v.operation)
            for k, v in REGISTRY.items()
            if k not in ("summary", "catalog", "dashboard.open", "history.query", "history.record", "knowledge", "git.diff")
        }
        self.assertEqual(projected, expected)
        self.assertEqual(len(expected), 46)
        for key in ("test.publish", "test.sync"):
            self.assertEqual(REGISTRY[key + "_preview"].effect, "read")
            self.assertEqual(REGISTRY[key].effect, "write")

    def test_projected_conditions(self):
        from jsonschema import Draft202012Validator

        from spydell.mcp_catalog import REGISTRY

        def check(key, args, valid):
            with self.subTest(key=key, args=args):
                validator = Draft202012Validator(REGISTRY[key].schema)
                self.assertEqual(validator.is_valid(args), valid)

        change = {"change": "records"}
        task = {**change, "task": "1.2"}
        previous = {"session": "s", "recipient": "lead", "previous": "v"}
        for action in ("finish", "update", "tasks"):
            check("action", {**change, "action": action}, True)
            for view in ("context", "handoff"):
                check(view, {**task, "action": action}, False)
        check("action", {**change, "action": "plan"}, False)
        for key, args in [
            ("handoff", {**task, "action": "plan"}),
            ("context", task),
            ("action", {**change, "action": "verify"}),
            ("ask", {"question": "Save"}),
        ]:
            check(key, {**args, **previous}, True)
            for missing in ("session", "recipient"):
                partial = previous.copy()
                del partial[missing]
                check(key, {**args, **partial}, False)
        paths = {"paths": ["docs/map.md"]}
        for fields, valid in [
            ({}, False),
            ({"question": "Save?"}, True),
            ({"questions": [{"text": "Save?"}]}, True),
            ({"questions": []}, False),
            ({"questions": [{"text": "Save?"}], "references": []}, False),
            ({"questions": [{"text": "Save?"}], "question": "Save?"}, False),
            ({"paths": ["a", "b"], "question": "Save?"}, False),
        ]:
            check("questions", {**paths, **fields}, valid)
        for name in ("source", "case", "selection", "build"):
            check("test.status", {**change, "request_id": "r", name: "local"}, False)
        check("test.status", {**change, "request_id": "r"}, True)
        check("test.status", {**change, "build": "b", "case": "Q01"}, True)

    def test_limits_match_the_readers(self):
        from jsonschema import Draft202012Validator

        from spydell.mcp_catalog import REGISTRY

        for key, base, bad in [
            (
                "action",
                {"change": "records", "action": "spec"},
                [{"task": "1.1"}, {"recipient": "r"}, {"build": "b"}],
            ),
            ("action", {"change": "records", "action": "implement"}, [{"build": "b"}]),
            (
                "handoff",
                {"change": "records", "task": "1.2"},
                [{"step": "queue"}, {"profiles": ["user"]}, {"criterion": "ok"}],
            ),
            (
                "next",
                {"change": "records"},
                [{"brief": "Plan"}, {"constraints": "Read only"}],
            ),
            ("glossary", {"change": "records"}, [{"paths": ["a"]}, {"domain": "foo"}]),
            (
                "ask",
                {"question": "Save"},
                [
                    {"source": "guide"},
                    {"cursor": "x"},
                    {"full": True},
                    {"defer_evidence": True, "include_evidence": True},
                ],
            ),
            (
                "ask",
                {"source": "guide", "question": "Save", "action": "spec"},
                [{"change": "records"}, {"paths": ["x"]}],
            ),
            (
                "test.render",
                {"change": "records", "case": "Q01"},
                [
                    {"suite": "qa"},
                    {"previous": "x"},
                    {"recipient": "bot"},
                    {"format": "csv"},
                ],
            ),
            (
                "test.report",
                {"change": "records", "build": "b"},
                [{"source": "other"}, {"selection": "[]"}],
            ),
            (
                "test.status",
                {"change": "records", "build": "b"},
                [{"source": "published", "selection": "[]"}],
            ),
            (
                "test.import",
                {
                    "change": "records",
                    "build": "b",
                    "revision": "r",
                    "path": "run.json",
                    "source": "ci",
                },
                [{"format": "blob"}, {"format": "junit"}],
            ),
        ]:
            with self.subTest(key=key):
                validator = Draft202012Validator(REGISTRY[key].schema)
                self.assertTrue(validator.is_valid(base))
                for fields in bad:
                    self.assertFalse(validator.is_valid({**base, **fields}), fields)
        render = Draft202012Validator(REGISTRY["test.render"].schema)
        self.assertFalse(render.is_valid({"change": "records"}))
        self.assertTrue(
            render.is_valid(
                {
                    "change": "records",
                    "case": "Q01",
                    "previous": "v",
                    "restore_context": True,
                }
            )
        )
        self.assertTrue(
            render.is_valid(
                {
                    "change": "records",
                    "suite": "regression",
                    "previous": "v",
                    "session": "s",
                }
            )
        )

    def test_resource_forms_and_nested_fields(self):
        from spydell.mcp_adapter import resolve
        from spydell.mcp_discovery import example

        create = example("resource")["arguments"]
        read = example("resource_edit")["arguments"]
        updates = {**read["resource"], "mode": "update"}
        for key, args in [
            ("resource", read),
            ("resource_edit", {**read, "resource": updates}),
            (
                "resource_edit",
                {**read, "resource": {**read["resource"], "revision": "a" * 64}},
            ),
            ("resource", {**create, "resource": {**create["resource"], "case": {}}}),
            ("move.preview", {"request": {"change": "records"}}),
            ("bundle.create", {"change": "records", "resources": [], "matrix": []}),
        ]:
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "invalid_arguments"),
            ):
                resolve("execute", {"operation": key, "arguments": args})

    def test_resource_creation_reference_limit(self):
        from spydell.mcp_adapter import resolve
        from spydell.mcp_discovery import example

        for key in ("resource", "bundle.create"):
            with self.subTest(operation=key):
                request = example(key)
                args = request["arguments"]
                record = args["resource"] if key == "resource" else args["resources"][0]
                record["references"] = [
                    {"type": "nav", "label": "Guide", "target": f"docs/{i}.md"}
                    for i in range(30)
                ]
                resolve("execute", request)
                record["references"].append({"type": "nav", "label": "More", "target": "docs/30.md"})
                with self.assertRaisesRegex(ValueError, "invalid_arguments"):
                    resolve("execute", request)

    def test_resource_creation_lines(self):
        from copy import deepcopy

        from jsonschema import Draft202012Validator

        from spydell.mcp_catalog import REGISTRY
        from tests.mcp_baseline.candidate import CASES

        bad = ["я" * 12001, "", " \t", "a\n", "\rb", "<!--", "<a id>"]
        for key in ("resource", "bundle.create"):
            validator = Draft202012Validator(REGISTRY[key].schema)
            for record in deepcopy(CASES["bundle_create"]["args"]["resources"]):
                args = {"change": "demo", "resource": record}
                if key == "bundle.create":
                    args = {"change": "demo", "resources": [record], "matrix": []}
                paths = [k for k in ("section", "title", "text") if k in record]
                for group in ("case", "scenario"):
                    paths.extend(f"{group}.{k}" for k in record.get(group, {}))
                for path in paths:
                    group, _, field = path.rpartition(".")
                    obj = record[group] if group else record
                    original = obj[field]
                    with self.subTest(key=key, kind=record["kind"], path=path):
                        obj[field] = "я" * 12000
                        self.assertTrue(validator.is_valid(args))
                        for value in bad + (["a|b"] if group == "case" else []):
                            obj[field] = value
                            self.assertFalse(validator.is_valid(args), value[:15])
                    obj[field] = original

    def test_resource_edit_identifiers(self):
        from jsonschema import Draft202012Validator

        from spydell.mcp_catalog import REGISTRY

        validator = Draft202012Validator(REGISTRY["resource_edit"].schema)
        for kind, good, bad in [
            ("task", ["1", "1.2.3"], ["Q01", "1.", "1..2", "1\n"]),
            ("qa", ["Q1", "q01", "QA-1", "qa-01", "Qa-3"], ["1", "Q-1", "QA1", "Q1\n"]),
            ("requirement", ["я", "Access rules", "я" * 200], ["я" * 201, "a\rb", "a\nb"]),
        ]:
            for code in good + bad + ["", " ", " " + good[0], good[0] + "\t", 1]:
                with self.subTest(kind=kind, code=code):
                    record = dict(kind=kind, path="x", mode="read", id=code)
                    args = {"change": "demo", "resource": record}
                    self.assertEqual(validator.is_valid(args), code in good)

    def test_resource_dependencies_and_references(self):
        from jsonschema import Draft202012Validator

        from spydell.mcp_catalog import REGISTRY
        from spydell.mcp_discovery import example

        for key in ("resource", "bundle.create", "resource_edit"):
            args = example(key)["arguments"]
            bundle = key == "bundle.create"
            record = args["resources"][0] if bundle else args["resource"]
            if bundle:
                args["resources"].insert(0, dict(record, text="First."))
            if key == "resource_edit":
                record.update(mode="update", revision="a" * 64)
            validator = Draft202012Validator(REGISTRY[key].schema)
            for dependencies, valid in [
                (["1", "1.2"], True),
                (["1", "1"], False),
                (["1\n"], False),
                (["abc"], False),
                (["@0"], bundle),
            ]:
                with self.subTest(key=key, dependencies=dependencies):
                    record["dependencies"] = dependencies
                    self.assertEqual(validator.is_valid(args), valid)
            del record["dependencies"]
            for label, target in [(" ", "a"), ("[x]", "a"), ("a", " "), ("a", "x\n")]:
                with self.subTest(key=key, label=label, target=target):
                    record["references"] = [dict(type="nav", label=label, target=target)]
                    self.assertFalse(validator.is_valid(args))

    def test_resource_update_limits(self):
        from jsonschema import Draft202012Validator

        from spydell.mcp_catalog import REGISTRY
        from spydell.mcp_discovery import example

        validator = Draft202012Validator(REGISTRY["resource_edit"].schema)
        read = example("resource_edit")["arguments"]
        update = dict(read["resource"], mode="update", revision="a0" * 32)
        edits = [{"old": f"word{i}", "new": ""} for i in range(31)]
        refs = [
            {"type": "nav", "label": "Guide", "target": f"docs/{i}.md"}
            for i in range(31)
        ]
        for fields, valid in [
            ({}, False),
            ({"replacements": []}, False),
            ({"references": []}, False),
            ({"references": [], "replacements": []}, False),
            ({"dependencies": []}, True),
            ({"dependencies": [], "references": [], "replacements": []}, True),
            ({"references": [], "replacements": edits[:30]}, True),
            ({"replacements": [], "references": refs[:30]}, True),
            ({"replacements": edits}, False),
            ({"references": refs}, False),
            ({"replacements": [{"old": "a", "new": "я" * 12000}]}, True),
            ({"replacements": [{"old": "a", "new": "я" * 12001}]}, False),
            ({"replacements": [{"old": "[x]", "new": ""}]}, False),
            ({"replacements": [{"old": "a", "new": "x\n"}]}, False),
        ]:
            with self.subTest(fields=list(fields), valid=valid):
                args = {**read, "resource": {**update, **fields}}
                self.assertEqual(validator.is_valid(args), valid)
        for revision in ("a" * 63, "a" * 65, "A" * 64, "z" * 64, "a" * 64 + "\n"):
            with self.subTest(revision=revision):
                resource = dict(update, revision=revision, dependencies=[])
                self.assertFalse(validator.is_valid({**read, "resource": resource}))
