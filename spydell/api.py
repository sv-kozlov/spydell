"""Shared public argument contract for CLI, MCP and managed assignments."""

import re
from pathlib import Path

from .journey import FIELDS as JOURNEY_FIELDS
from .design_audit import SCHEMA as DESIGN_SCHEMA
from .actions import GUIDES
from .assignments import ACTIONS, PROFILE_LIST, TASK_FIELDS
from .state import identifier
from .domain import RELATIONS

if (Path(__file__).parent / "question_plan.py").is_file():
    from . import question_plan
else:
    from skills.spydell.scripts import questions as question_plan

TEXT = {"type": "string", "minLength": 1}
FLAG = {"type": "boolean"}
VIEWS = ("matrix", "report", "context", "handoff")
POSITIVE = {"type": "integer", "minimum": 1}
STEP_LIST = {"type": "array", "items": {"oneOf": [
    TEXT, {"type": "array", "items": TEXT, "minItems": 1},
]}}
PRESENTATION = {
    "type": "string", "enum": list(question_plan.PRESENTATION_LIMIT),
    "description": "Choose voice for audio only, comparison for visual choices, prototype for hands-on trials, or animation for motion. Use shared for one visual per group, diagram for one per question, or text for no visuals.",
}
PLAN = {
    "type": "object", "additionalProperties": False, "minProperties": 1,
    "description": "Preview question_plan without writing files. Supply groups and known limits for sizing. Check joined_before against the request for groups sharing a message.",
    "properties": {
        "visible_limit": {**POSITIVE, "description": "Screen capacity, only when specified as a number"},
        "limit": {**POSITIVE, "description": "Maximum questions per message requested by the user"},
        "presentation": {**PRESENTATION, "description": "Default presentation for all groups. " + PRESENTATION["description"]},
        "visual_id": {**TEXT, "description": "Use with shared when one visual applies to the whole series."},
        "groups": {"type": "array", "minItems": 1,
                   "description": "Supply groups in order. A new group can share a message. Specify count, difficulty and any change in presentation.",
                   "items": {
            "type": "object", "additionalProperties": False, "required": ["difficulty"],
            "properties": {
                "count": {**POSITIVE, "maximum": 10000, "description": "Number of independent answers. Count a shared choice once."},
                "limit": {**POSITIVE, "description": "Limit for this group only"},
                "break_before": {"type": "boolean", "description": "Set on the group after a required message break. A change in difficulty alone does not require a break."},
                "difficulty": {"type": "string", "enum": list(question_plan.LIMIT)},
                "presentation": PRESENTATION,
                "visual_id": {**TEXT, "description": "For shared only. Use the same ID for the same visual across groups and a new ID for a different visual."},
            },
        }},
        "checks": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["expected", "actual"],
            "properties": {"expected": STEP_LIST, "actual": STEP_LIST},
        }},
        "colors": {"type": "array", "minItems": 1, "items": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "items": {"type": "string", "pattern": "^#[a-fA-F0-9]{6}$"},
        }},
        "review": {"type": "object", "additionalProperties": False, "required": ["draft"],
                   "description": "Flag wording for manual review of the draft. This check cannot establish meaning or authorship.",
                   "properties": {"draft": {"type": "string", "minLength": 1, "maxLength": 20000}}},
    },
}
TEST_OPERATIONS = {
    "test_query": {
        "plan": ("", "base suite view"),
        "publish": ("build revision selection","review"),
        "report": ("build","source case selection"),
        "inventory": ("","base"),
        "retest": ("from_build build run_id attempt_id owner defect","base"),
        "sync": ("","path revision"),
        "status": ("", "build selection request_id source case"),
        "render": ("", "case suite recipient session previous limit restore_context format"),
    },
    "test_record": {"publish": ("build revision selection expected","review"),
                    "sync": ("revision","path"),
                    "reconcile": ("request_id lease version actor proof outcome cleanup",""), "record": ("build revision path", ""), "import": ("build revision source path", "format run_id environment")},
}


def testing_schema(operations):
    keys = set(" ".join(" ".join(fields) for fields in operations.values()).split())
    types = {"version":POSITIVE, "limit": POSITIVE, "restore_context": FLAG}
    return {"type": "object", "additionalProperties": False, "required": ["operation","change"],
            "properties": {"change": TEXT, "operation":{"type":"string","enum":list(operations)},
                           **{key:types.get(key,TEXT) for key in sorted(keys)}}}


RUN_FIELDS = "change revision build suite environment request_id".split()
SCHEMAS = {
    "test_run": {"type":"object", "additionalProperties":False, "required":RUN_FIELDS,
                 "properties":{key:TEXT for key in RUN_FIELDS}},
    **{tool:testing_schema(ops) for tool,ops in TEST_OPERATIONS.items()},
    "init": {"type": "object", "additionalProperties": False, "properties": {}, "required": []},
    "ids_export": {"type": "object", "additionalProperties": False, "properties": {}, "required": []},
    "config_check": {"type": "object", "additionalProperties": False, "required": [],
                     "properties": {"bundle": {**FLAG, "description": "Check shared bundle history and limits before preparing resources."}}},
    "bundle_create": {"type": "object", "additionalProperties": False, "required": ["change", "resources", "matrix"],
                      "properties": {"change": TEXT, "resources": {"type": "array", "items": {"type": "object"}},
                                     "matrix": {"type": "array", "items": {"type": "object"}}}},
    "transaction_recover": {"type": "object", "additionalProperties": False, "properties": {}, "required": []},
    "move_preview": {"type": "object", "additionalProperties": False, "required": ["request"],
                     "properties": {"request": {"type": "object"}}},
    "move_apply": {"type": "object", "additionalProperties": False, "required": ["request", "version"],
                   "properties": {"request": {"type": "object"}, "version": TEXT}},
    "ids_compare": {"type": "object", "additionalProperties": False, "required": ["left", "right"],
                    "properties": {"left": {"type": "object"}, "right": {"type": "object"}}},
    "ask": {
        "type": "object",
        "additionalProperties": False,
        "required": ["question"],
        "properties": {
            "question": TEXT,
            "change": TEXT,
            "history": FLAG,
            "lookup": {**FLAG, "description": "One decision in one map, without reverse search"},
            "full": FLAG,
            "defer_evidence": FLAG,
            "include_evidence": {**FLAG, "description": "Read spydell:evid sources during search"},
            "paths": {"type": "array", "items": TEXT},
            "session": TEXT,
            "recipient": TEXT,
            "previous": TEXT,
            "action": TEXT,
            "version": TEXT,
            "budget": {"type": "integer", "minimum": 1},
            "limit": {"type": "integer", "minimum": 1},
            "cursor": TEXT,
            "source": {"type": "string", "enum": ["planning", "code", "guide"]},
        },
    },
    "execute": {
        "type": "object",
        "additionalProperties": False,
        "required": ["operation"],
        "if": {"properties": {"operation": {"enum": ["next", "questions", "question_plan", "glossary"]}}},
        "else": {"required": ["change"]},
        "properties": {
            "operation": {
                "type": "string",
                "enum": [
                    "next",
                    "readiness",
                    "dependencies",
                    "coverage",
                    "glossary",
                    "action",
                    "incoming",
                    "questions",
                    "question_plan",
                    "resource",
                    "resource_edit",
                    *VIEWS,
                ],
            },
            "domain": {**TEXT, "description": "Context name in GLOSSARY-MAP.md for glossary without a change"},
            "brief": {
                **TEXT,
                "description": "Goal for a quick project check before priorities are approved",
            },
            "profiles": {**PROFILE_LIST, "description": "Assignment profiles for context or handoff"},
            "include_instructions": {**FLAG, "description": "Include the instructions along with their references"},
            "restore_context": {**FLAG, "description": "Restore context or handoff after compaction even if a previous version was supplied"},
            "goal": {**TEXT, "description": "Current assignment goal for context or handoff"},
            "criterion": {**TEXT, "description": "How to verify the assignment result"},
            "constraints": {**TEXT, "description": "Constraints on the current assignment"},
            "change": TEXT,
            "action": {"type": "string", "enum": [*GUIDES, "plan"]},
            "paths": {"type": "array", "items": TEXT},
            "plan": PLAN,
            "question": {**TEXT, "description": "Final question text to record"},
            "references": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["label", "target", "type"], "properties": {
                    "label": TEXT, "target": TEXT,
                    "type": {"type": "string", "enum": list(RELATIONS)}}}},
            "questions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["text"], "properties": {"text": TEXT,
                    "references": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                        "required": ["label", "target", "type"], "properties": {
                            "label": TEXT, "target": TEXT,
                            "type": {"type": "string", "enum": list(RELATIONS)}}}}}}},
            "resource": {"type": "object", "description": "Task, requirement or check record",
                "required": ["kind", "path"], "additionalProperties": False,
                "properties": {"kind": {"type": "string", "enum": ["task", "requirement", "qa"]},
                    "path": TEXT, "section": TEXT, "title": TEXT, "text": TEXT,
                    "id": TEXT, "mode": {"type": "string", "enum": ["read", "update"]},
                    "revision": TEXT,
                    "replacements": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                        "required": ["old", "new"], "properties": {"old": TEXT, "new": {"type": "string"}}}},
                    "dependencies": {"type": "array", "items": TEXT},
                    **TASK_FIELDS,
                    "references": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                        "required": ["label", "target", "type"], "properties": {
                            "label": TEXT, "target": TEXT,
                            "type": {"type": "string", "enum": list(RELATIONS)}}}},
                    "scenario": {"type": "object", "additionalProperties": False, "required": ["title", "when", "then"],
                        "properties": {"title": TEXT, "when": TEXT, "then": TEXT}},
                    "case": {"type": "object", "additionalProperties": False,
                        "required": ["role", "preconditions", "actions", "expected", "observed", "scenario", "executor"],
                        "properties": {key: TEXT for key in ("role", "preconditions", "actions", "expected", "observed", "scenario", "executor")}}}},
            "task": TEXT,
            "proposed": TEXT,
            "build": TEXT,
            "case": TEXT,
            "decision": {**TEXT, "pattern": r"^[Rr]\d+_[Qq]\d+$", "description": "Decision ID in the selected matrix"},
            "requirement": {**TEXT, "description": "Exact requirement ID or title in the matrix"},
            "detail": {"type": "string", "enum": ["summary", "full"]},
            "max_tokens": {"type": "integer", "minimum": 1},
            "include_matrix": {**FLAG, "description": "Include matrix counts and issues with action update"},
            "section": {"type": "string", "enum": ["technical", "qa"]},
            "session": TEXT,
            "recipient": TEXT,
            "previous": TEXT,
        },
    },
}


def _request(required, **properties):
    return {"type": "object", "additionalProperties": False, "required": required.split(),
            "properties": properties}


def _list(item, **limits):
    return {"type": "array", "items": item, **limits}


_EDIT_LIST = _list(SCHEMAS["execute"]["properties"]["resource"], minItems=1, maxItems=30)
_SNAPSHOT = {"type": "object"}
WORKFLOW = {
    "design_audit": DESIGN_SCHEMA,
    "matrices_check": _request("changes", changes=_list(TEXT, minItems=1, maxItems=128),
                               baseline=_list(_SNAPSHOT, maxItems=128), export=FLAG, details=FLAG),
    "matrices_compare": _request("pairs", pairs=_list(
        _request("before after", before=_SNAPSHOT, after=_SNAPSHOT), minItems=1, maxItems=128), details=FLAG),
    "task_complete": _request("change task revision source_revision evidence decision",
                              change=TEXT, task=TEXT, revision=TEXT, source_revision=TEXT,
                              decision={"type":"string","enum":["verified"]}, evidence=TEXT, build=TEXT),
    "resources_preview": _request("change resources", change=TEXT, resources=_EDIT_LIST),
    "resources_apply": _request("change resources expected", change=TEXT, resources=_EDIT_LIST, expected=TEXT),
    "journey_check": dict(_request("", steps=_list(
        _request("", **{k: FLAG if k=="ui" else {"type":"string"} for k in JOURNEY_FIELDS})),
        markdown=TEXT, screens=_list(TEXT), cases=_list(TEXT)),
        oneOf=[{"required":["markdown"]},{"required":["steps"]}]),
}
SCHEMAS.update(WORKFLOW)


def validate(name, args):
    schema = SCHEMAS.get(name)
    if (
        not schema
        or not isinstance(args, dict)
        or not set(schema["required"]) <= args.keys() <= schema["properties"].keys()
    ):
        raise ValueError("Неизвестный вызов, пропущенные или лишние параметры")
    for option, value in args.items():
        field = schema["properties"][option]
        typ = {"boolean": bool, "integer": int, "string": str, "array": list, "object": dict}[
            field["type"]
        ]
        if (
            type(value) is not typ
            or (typ is int and value < 1)
            or (typ is str and not value.strip())
        ):
            raise ValueError(f"Недопустимый параметр {option}")
        if "enum" in field and value not in field["enum"]:
            raise ValueError(f"Неизвестное значение {option}")
    if name == "test_run":
        identifier(args["change"])
        return
    if name in TEST_OPERATIONS:
        if args["operation"]=="status":
            if bool(args.get("build")) == bool(args.get("request_id")) or ("request_id" in args and {"selection","source","case"} & args.keys()):
                raise ValueError("Укажите сборку либо исходный request_id")
        needed, options = TEST_OPERATIONS[name][args["operation"]]
        required = {"change","operation",*needed.split()}
        if not required <= args.keys() <= required.union(options.split()):
            raise ValueError("Пропущенные или лишние параметры операции")
        return
    if name == "execute":
        op = args["operation"]
        if "brief" in args and (op != "next" or "change" in args):
            raise ValueError("Краткая сверка доступна только для next всего проекта")
        if "goal" in args and op not in ("context", "handoff"):
            raise ValueError("Укажите goal только для context или handoff")
        if {"criterion", "constraints"} & args.keys() and not ({"goal", "brief"} & args.keys()):
            raise ValueError("Для критерия и ограничений укажите goal или brief")
        if "domain" in args and (op != "glossary" or "change" in args):
            raise ValueError("Укажите domain только для glossary без пакета")
        if op == "question_plan":
            if set(args) != {"operation", "plan"}:
                raise ValueError("Для question_plan передайте только объект plan")
            return
        if "plan" in args:
            raise ValueError("plan доступен только для question_plan")
        if op not in ("next", "questions", "glossary") and "change" not in args:
            raise ValueError("Укажите пакет через --change")
        if op == "questions":
            if ("paths" not in args or len(args["paths"]) != 1
                or ("question" in args) == ("questions" in args)
                or ("questions" in args and "references" in args)
                or set(args) - {"operation", "paths", "question", "questions", "references"}):
                raise ValueError("Для questions укажите одну карту и вопрос или список вопросов")
        elif {"question", "questions", "references"} & args.keys():
            raise ValueError("Вопрос и ссылки допустимы только для questions")
        if op in ("resource", "resource_edit"):
            if set(args) != {"operation", "change", "resource"}:
                raise ValueError("Укажите пакет и объект resource")
        elif "resource" in args:
            raise ValueError("Объект resource доступен только для операций с ресурсами")
        if op in ("context", "handoff") and "task" not in args:
            raise ValueError("Укажите задачу")
        if "restore_context" in args and op not in ("context", "handoff"):
            raise ValueError("Восстановление доступно только для context и handoff")
        if op in VIEWS and "proposed" in args:
            raise ValueError("Представление не принимает предполагаемую отметку")
        if "decision" in args and not re.fullmatch(r"R\d+_Q\d+", args["decision"], re.I):
            raise ValueError("Укажите полный код решения, например R1_Q2")
        if "include_matrix" in args and (op != "action" or args.get("action") != "update"):
            raise ValueError("Сводка матрицы доступна только для action update")
        if {"detail", "max_tokens", "decision", "requirement"} & args.keys() and op != "matrix":
            raise ValueError("Укажите detail, max_tokens, decision и requirement только для matrix")
        if ("section" in args and op != "report") or ("case" in args and op not in ("matrix", "report")):
            raise ValueError("Отбор результатов доступен только для report")
        if {"session", "recipient", "previous"} & args.keys() and not (
            op in ("context", "handoff") or (op == "action" and args.get("action") in ("implement", "verify", "finish"))
        ):
            raise ValueError("Повтор доступен для context, handoff и проверки действия")
        if (
            "build" in args
            and op
            not in (
                "next",
                "coverage",
                "context",
                "handoff",
                "report",
                "readiness",
                "dependencies",
            )
            and args.get("action") not in ("verify", "finish")
            and not (
                args.get("action") == "implement"
                and ("task" in args or "proposed" in args)
            )
        ):
            raise ValueError("Сборка допустима только при проверке результатов")
        assignment = op in ("context", "handoff") and "action" in args
        if assignment:
            if args["action"] not in ACTIONS:
                raise ValueError("Неизвестное действие поручения")
            if "profiles" in args:
                from .assignments import task_fields

                task_fields({"profiles": args["profiles"]})
        elif {"profiles", "include_instructions"} & args.keys():
            raise ValueError("Укажите действие для context или handoff")
        elif op == "action":
            if args.get("action") not in GUIDES:
                raise ValueError("Укажите действие проверки")
        elif "action" in args:
            raise ValueError("Действие доступно для action, context и handoff")
        if op == "glossary" and "paths" in args:
            if "change" in args or not args["paths"]:
                raise ValueError("Для glossary укажите пакет или список документов")
        elif (op in ("incoming", "questions")) != ("paths" in args) or args.get("paths") == []:
            raise ValueError("Укажите старый адрес только для incoming")
        if (
            {"task", "proposed"} & args.keys()
            and op not in ("readiness", "dependencies", *VIEWS)
            and args.get("action") != "implement"
        ):
            raise ValueError("Номер допустим при проверке исполнения")
    if args.get("lookup") and args.get("source", "planning") != "planning":
        raise ValueError("lookup доступен только в planning")
    if args.get("source") == "guide" and (
        args.get("action") not in GUIDES
        or {"change", "paths", "full", "history", "version", "defer_evidence", "include_evidence"} & args.keys()
    ):
        raise ValueError("Для справки укажите действие и тему без путей проекта")
    if "change" in args:
        identifier(args["change"])
    for path in args.get("paths", []):
        if (
            not isinstance(path, str)
            or not path
            or Path(path).is_absolute()
            or ".." in Path(path).parts
            or "\0" in path
        ):
            raise ValueError("Ожидается относительный путь внутри проекта")
    if args.get("full") and ("change" not in args or args.get("paths")):
        raise ValueError("Для полного пакета задайте изменение без ограничения путей")
    if args.get("defer_evidence") and (
        args.get("full") or args.get("include_evidence") or args.get("action") in {"verify", "finish"}
    ):
        raise ValueError("При проверке, завершении и полном чтении свидетельства не откладываются")
    if args.get("source") == "code" and args.get("change"):
        raise ValueError("Состояние изменения доступно только в области planning")
    if args.get("previous") and not (args.get("recipient") and args.get("session")):
        raise ValueError("Для повтора укажите сессию и получателя")
    if args.get("cursor") and not args.get("limit"):
        raise ValueError("Для продолжения нужен тот же предел")
    for option in ("task", "proposed"):
        if option in args and (
            not re.fullmatch(r"\d+(?:\.\d+)*", args[option])
            or args.get("operation") == "coverage"
        ):
            raise ValueError(
                "Ожидается номер задачи для проверки зависимостей или допуска"
            )
    if "proposed" in args and args.get("task", args["proposed"]) != args["proposed"]:
        raise ValueError("Проверяйте одну задачу за раз")
