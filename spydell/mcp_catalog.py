"""One projection of subject schemas. No project I/O or handler execution."""

import json
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256

from . import api, interview_schema
from .bundle_history import BUNDLE_LIMIT


@dataclass(frozen=True)
class Entry:
    tool: str
    handler: str
    operation: str | None
    schema: dict
    effect: str

    @property
    def version(self):
        contract = (self.tool, self.handler, self.operation, self.schema, self.effect)
        return sha256(json.dumps(contract, sort_keys=True).encode()).hexdigest()[:16]

    def access(self, args):
        if self.effect == "mode":
            return "read" if args["resource"]["mode"] == "read" else "write"
        return self.effect


def _object(required, fields):
    return {
        "type": "object",
        "additionalProperties": False,
        "required": sorted(required),
        "properties": fields,
    }


def _subject(name, required, optional):
    keys = required.split()
    fields = api.SCHEMAS[name]["properties"]
    return _object(keys, {k: fields[k] for k in keys + optional.split()})


# Each row narrows the existing union. Preserve the subject's conditional
# validation too (e.g. paths vs change and previous vs restore_context).
_VIEW = "action profiles include_instructions restore_context goal criterion constraints build session recipient previous"
_EXEC = {
    "next": ("", "change brief criterion constraints build"),
    "readiness": ("change", "task proposed build"),
    "dependencies": ("change", "task proposed build"),
    "coverage": ("change", "build"),
    "action": ("change action", "task proposed build session recipient previous include_matrix"),
    "glossary": ("", "change paths domain"),
    "incoming": ("change paths", ""),
    "questions": ("paths", "question questions references"),
    "question_plan": ("plan", ""),
    "resource": ("change resource", ""),
    "resource_edit": ("change resource", ""),
    "matrix": ("change", "task decision requirement case detail max_tokens"),
    "report": ("change", "task build section case"),
    "context": ("change task", _VIEW),
    "handoff": ("change task", _VIEW),
}

_STANDALONE = {
    "matrices.check": ("matrices_check", "read"),
    "matrices.compare": ("matrices_compare", "read"),
    "task.complete": ("task_complete", "write"),
    "resources.preview": ("resources_preview", "read"),
    "resources.apply": ("resources_apply", "write"),
    "design.audit": ("design_audit", "read"),
    "journey.check": ("journey_check", "read"),
    "config.check": ("config_check", "read"),
    "ids.export": ("ids_export", "read"),
    "ids.compare": ("ids_compare", "read"),
    "move.preview": ("move_preview", "read"),
    "project.init": ("init", "write"),
    "bundle.create": ("bundle_create", "write"),
    "transaction.recover": ("transaction_recover", "write"),
    "move.apply": ("move_apply", "write"),
}
_PAGE = {
    "limit": api.POSITIVE,
    "cursor": api.TEXT,
    "recipient": api.TEXT,
    "session": api.TEXT,
}
STEPS = {
    "explore.start": ("catalog", "config.check", "project.init", "dashboard.open"),
    "explore.evidence": ("ask", "glossary", "incoming", "history.query", "knowledge", "git.diff"),
    "implement.history": ("history.query", "history.record"),
    "explore.interview": ("question_plan", "questions", "show_interview"),
    "spec.scope": ("ask", "action", "glossary"),
    "spec.author": ("resource", "resource_edit", "bundle.create"),
    "spec.checks": ("coverage", "matrix", "test.inventory", "test.plan"),
    "update.impact": ("incoming", "ids.export", "ids.compare", "test.inventory"),
    "update.edit": ("resource_edit", "move.preview", "move.apply", "resources.preview", "resources.apply"),
    "spec.matrices": ("matrices.check", "matrices.compare"),
    "verify.design": ("design.audit", "journey.check"),
    "implement.complete": ("task.complete",),
    "update.recovery": ("transaction.recover", "config.check"),
    "update.cards": ("test.sync_preview", "test.sync"),
    "tasks.split": ("resource", "resource_edit", "bundle.create", "dependencies"),
    "plan.queue": ("next", "dependencies", "readiness"),
    "plan.assign": ("context", "handoff"),
    "implement.readiness": ("readiness", "dependencies", "coverage"),
    "implement.tests": ("test.plan", "test_run", "test.status"),
    "implement.handoff": ("context", "handoff"),
    "verify.inspect": ("summary", "report", "matrix", "action"),
    "verify.direct": ("test.render", "test.record", "test.status"),
    "verify.integrate": ("test_run", "test.import", "test.report"),
    "verify.recovery": ("test.status", "test.reconcile", "test.retest"),
    "verify.evidence": ("test.report", "test.publish_preview", "test.publish"),
    "finish.prerequisites": ("action", "summary", "report", "coverage"),
}

CATALOG = _object(
    ["source"],
    {
        "source": {"const": "catalog"},
        "change": api.TEXT,
        "operation": api.TEXT,
        "stage": api.TEXT,
        "step": api.TEXT,
        "question": api.TEXT,
        **_PAGE,
    },
)
SUMMARY = _object(["change", "build"], {"change": api.TEXT, "build": api.TEXT, **_PAGE})


def _requires(*names):
    return {"required": list(names)}


def _any(*names):
    return {"anyOf": [_requires(name) for name in names]}


def _without(*names):
    return {"not": _any(*names)}


def _when(schema, condition, constraint):
    schema.setdefault("allOf", []).append({"if": condition, "then": constraint})


def _value(field, *values):
    return {**_requires(field), "properties": {field: {"enum": list(values)}}}


CATALOG.update(_any("operation", "stage", "step", "question"))
_when(CATALOG, _requires("operation"), _without("question", "cursor"))
CATALOG["properties"]["question"] = dict(api.TEXT, pattern=r"\w")


def _project(key, schema):
    fields = schema["properties"]
    if "previous" in fields:
        schema["dependentRequired"] = {"previous": ["session", "recipient"]}
    if key == "action":
        fields["action"] = {"type": "string", "enum": list(api.GUIDES)}
        _when(schema, _requires("include_matrix"), _value("action", "update"))
        _when(schema, _any("task", "proposed"), _value("action", "implement"))
        _when(
            schema,
            _any("session", "recipient", "build"),
            _value("action", "implement", "verify", "finish"),
        )
        _when(
            schema,
            {"allOf": [_value("action", "implement"), _requires("build")]},
            _any("task", "proposed"),
        )
    elif key in ("context", "handoff"):
        fields["action"] = {"type": "string", "enum": list(api.ACTIONS)}
        if key == "handoff":
            fields["step"] = api.TEXT
            for action in api.ACTIONS:
                options = [
                    name.split(".")[1]
                    for name in STEPS
                    if name.startswith(action + ".")
                ]
                _when(
                    schema,
                    _value("action", action),
                    {"properties": {"step": {"enum": options}}},
                )
        _when(
            schema,
            _any("profiles", "include_instructions", "step"),
            _requires("action"),
        )
        _when(schema, _any("criterion", "constraints"), _requires("goal"))
    elif key == "questions":
        fields["paths"] = dict(fields["paths"], minItems=1, maxItems=1)
        fields["references"] = dict(fields["references"], maxItems=30)
        fields["question"] = dict(fields["question"], maxLength=12000)
        item = _object(
            ["text"], {"text": fields["question"], "references": fields["references"]}
        )
        fields["questions"] = dict(
            fields["questions"], items=item, minItems=1, maxItems=30
        )
        schema["oneOf"] = [_requires("question"), _requires("questions")]
        _when(schema, _requires("questions"), _without("references"))
    elif key == "next":
        _when(schema, _requires("brief"), _without("change"))
        _when(schema, _any("criterion", "constraints"), _requires("brief"))
    elif key in ("incoming", "glossary"):
        fields["paths"] = dict(fields["paths"], minItems=1)
        if key == "glossary":
            _when(schema, _requires("change"), _without("paths", "domain"))
    elif key == "ask":
        schema["dependentRequired"]["cursor"] = ["limit"]
        _when(
            schema,
            _value("source", "guide"),
            {
                **_value("action", *api.GUIDES),
                **_without(
                    "change",
                    "paths",
                    "full",
                    "history",
                    "version",
                    "defer_evidence",
                    "include_evidence",
                ),
            },
        )
        _when(schema, _value("source", "code"), _without("change"))
        _when(
            schema,
            _value("full", True),
            {**_requires("change"), "properties": {"paths": {"maxItems": 0}}},
        )
        _when(
            schema,
            _value("defer_evidence", True),
            {
                "not": {
                    "anyOf": [
                        _value("full", True),
                        _value("include_evidence", True),
                        _value("action", "verify", "finish"),
                    ]
                }
            },
        )
    for name in ("task", "proposed"):
        if name in fields:
            fields[name] = dict(fields[name], pattern=r"^\d+(?:\.\d+)*$")
    if "proposed" in fields:
        fields["proposed"]["description"] = "If both are supplied, proposed must match task."
    return schema


def _testing(op, schema):
    fields = schema["properties"]
    if op == "status":
        schema["oneOf"] = [_requires("request_id"), _requires("build")]
        _when(schema, _requires("request_id"), _without("source", "selection", "case"))
    if op in ("report", "status"):
        fields["source"] = {"type": "string", "enum": ["local", "published"]}
        local = {"properties": {"source": {"const": "local"}}}
        if op == "report":
            local.update(_requires("source"))
        _when(schema, _requires("selection"), local)
    elif op == "render":
        schema["oneOf"] = [_requires("case"), _requires("suite")]
        fields["recipient"] = {"type": "string", "enum": ["human", "agent"]}
        fields["format"] = {"type": "string", "enum": ["markdown", "json"]}
        _when(
            schema,
            _requires("previous"),
            {"anyOf": [_requires("session"), _value("restore_context", True)]},
        )
    elif op == "import":
        fields["format"] = {"type": "string", "enum": ["run", "named", "junit"]}
        _when(schema, _value("format", "named", "junit"), _requires("environment"))
    elif op == "plan":
        from .testing.selection import VIEWS

        fields["view"] = {"type": "string", "enum": list(VIEWS)}
    elif op == "reconcile":
        fields["outcome"] = {
            "type": "string",
            "enum": ["completed", "failed", "cancelled"],
        }
        fields["cleanup"] = {"type": "string", "const": "passed"}
    elif op == "publish":
        fields["selection"] = dict(
            api.TEXT,
            pattern=r"^\s*\[\s*\{",
            description="JSON array encoded as text. Select one attempt per obligation using check_id, environment, stage, run_id, attempt_id and reason.",
        )
    return schema


def _resource(edit=False, *, bundle=False):
    fields = api.SCHEMAS["execute"]["properties"]["resource"]["properties"].copy()
    task_id = r"\d+(?:\.\d+)*"
    dependency = rf"(?:{task_id}|@[0-9]+)" if bundle else task_id
    fields["dependencies"] = dict(
        fields["dependencies"],
        uniqueItems=True,
        items={"type": "string", "pattern": rf"^{dependency}$", "not": {"pattern": r"\n"}},
    )
    refs = deepcopy(fields["references"])
    refs["maxItems"] = 30
    ref = refs["items"]["properties"]
    for key, forbidden in (
        ("label", r"[\[\]\\\r\n]|<!--|-->"),
        ("target", r"[<>\r\n]"),
    ):
        ref[key] = {**ref[key], "pattern": r"\S", "not": {"pattern": forbidden}}
    fields["references"] = refs
    if edit:
        keys = "kind path id mode revision replacements references dependencies"
        edit_fields = {k: fields[k] for k in keys.split()}
        edit_fields["revision"] = dict(
            fields["revision"], pattern=r"^[0-9a-f]{64}$", maxLength=64
        )
        replacements = deepcopy(fields["replacements"])
        replacements["maxItems"] = 30
        parts = replacements["items"]["properties"]
        for key in ("old", "new"):
            parts[key] = {**parts[key], "not": {"pattern": r"[\r\n<>\[\]|`]"}}
        parts["new"]["maxLength"] = 12000
        edit_fields["replacements"] = replacements
        edit_fields["id"] = {**fields["id"], "not": {"pattern": r"^\s|\s$|[\r\n]"}}
        result = _object(["kind", "path", "id", "mode"], edit_fields)
        for kind, constraint in (
            ("task", {"pattern": rf"^{task_id}$"}),
            ("qa", {"pattern": r"^[Qq](?:[Aa]-)?\d+$"}),
            ("requirement", {"maxLength": 200}),
        ):
            _when(result, _value("kind", kind), {"properties": {"id": constraint}})
        _when(result, _value("mode", "read"), {"maxProperties": 4})
        _when(
            result,
            _value("mode", "update"),
            {
                **_requires("revision"),
                "anyOf": [
                    _requires("dependencies"),
                    {
                        **_requires("replacements"),
                        "properties": {"replacements": {"minItems": 1}},
                    },
                    {
                        **_requires("references"),
                        "properties": {"references": {"minItems": 1}},
                    },
                ],
            },
        )
        _when(result, _requires("dependencies"), _value("kind", "task"))
        return result
    invalid = r"[\r\n]|<!--|<a "
    line = {**api.TEXT, "maxLength": 12000, "pattern": r"\S", "not": {"pattern": invalid}}
    cell = {**line, "not": {"pattern": invalid + r"|\|"}}
    for name in ("section", "title", "text"):
        fields[name] = line
    for name, value in (("scenario", line), ("case", cell)):
        group = fields[name]
        fields[name] = dict(group, properties=dict.fromkeys(group["properties"], value))
    common = ["kind", "path", "section", "references"]
    variants = {
        "task": "text dependencies profiles required_skills",
        "requirement": "title text scenario",
        "qa": "case",
    }
    allowed = set(common).union(*(v.split() for v in variants.values()))
    result = _object(
        ["kind", "path", "section"], {k: v for k, v in fields.items() if k in allowed}
    )
    result["description"] = "Supply links separately in references."
    for kind, keys in variants.items():
        required = ["text"] if kind == "task" else keys.split()
        excluded = sorted(allowed.difference(common, keys.split()))
        _when(
            result,
            _value("kind", kind),
            {**_requires(*required), **_without(*excluded)},
        )
    return result


def _standalone(handler):
    schema = api.SCHEMAS[handler]
    if handler in ("move_preview", "move_apply"):
        request = ["change", "kind", "id", "source", "destination", "section"]
        fields = dict.fromkeys(request, api.TEXT)
        fields["kind"] = api.SCHEMAS["execute"]["properties"]["resource"]["properties"][
            "kind"
        ]
        return dict(
            schema,
            properties={**schema["properties"], "request": _object(request, fields)},
        )
    if handler in ("resources_preview", "resources_apply"):
        result = deepcopy(schema)
        result["properties"]["resources"]["items"] = _resource(edit=True)
        return result
    if handler == "bundle_create":
        index = {"type": "integer", "minimum": 0}
        indices = {"type": "array", "minItems": 1, "items": index}
        row = _object(
            ["requirement", "tasks", "qa"],
            {"requirement": index, "tasks": indices, "qa": indices},
        )
        return dict(
            schema,
            properties={
                "change": api.TEXT,
                "resources": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": BUNDLE_LIMIT,
                    "items": _resource(bundle=True),
                },
                "matrix": {"type": "array", "maxItems": BUNDLE_LIMIT, "items": row},
            },
        )
    return schema


def _entries():
    for key, (required, optional) in _EXEC.items():
        schema = _project(key, _subject("execute", required, optional))
        if key in ("resource", "resource_edit"):
            schema["properties"]["resource"] = _resource(key == "resource_edit")
        effect = {
            "questions": "write",
            "resource": "write",
            "resource_edit": "mode",
        }.get(key, "read")
        yield key, Entry("execute", "execute", key, schema, effect)
    for key, (handler, effect) in _STANDALONE.items():
        yield key, Entry("execute", handler, None, _standalone(handler), effect)
    for handler, operations in api.TEST_OPERATIONS.items():
        for op, (required, optional) in operations.items():
            read = handler == "test_query"
            suffix = "_preview" if read and op in ("publish", "sync") else ""
            schema = _subject(handler, "change " + required, optional)
            _testing(op, schema)
            yield (
                "test." + op + suffix,
                Entry("execute", handler, op, schema, "read" if read else "write"),
            )
    from .history_cli import QUERY, RECORD
    yield "history.query", Entry("execute", "history_query", None, QUERY, "read")
    yield "history.record", Entry("execute", "history_record", None, RECORD, "write")
    yield "knowledge", Entry("execute", "knowledge", None, _object(["change"], {"change": api.TEXT}), "read")
    yield "git.diff", Entry("execute", "git_diff", None, _object([], {"change": api.TEXT, "base": api.TEXT}), "read")
    yield "summary", Entry("execute", "summary", None, SUMMARY, "read")
    yield "dashboard.open", Entry(
        "execute", "dashboard_open", None,
        _object([], {"no_open": {"type": "boolean", "description": "Return the local URL without opening the system browser."}}),
        "write",
    )
    yield "catalog", Entry("ask", "catalog", None, CATALOG, "read")
    yield (
        "ask",
        Entry("ask", "ask", None, _project("ask", dict(api.SCHEMAS["ask"])), "read"),
    )
    yield (
        "test_run",
        Entry("test_run", "test_run", None, api.SCHEMAS["test_run"], "run"),
    )
    yield (
        interview_schema.NAME,
        Entry(interview_schema.NAME, interview_schema.NAME, None, interview_schema.SCHEMA, "display"),
    )


REGISTRY = dict(_entries())
