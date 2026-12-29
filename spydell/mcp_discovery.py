"""Workflow-scoped help. Example values refer to a disposable records project."""

import re
from .mcp_catalog import REGISTRY, STEPS
from .mcp_pages import page

# The English phrase is the public label. Extra terms support native queries.
LABELS = {
    "matrices.check": ("Audit related changes", "матрицы пересечения пакетов"),
    "matrices.compare": ("Compare matrix snapshots", "сравнение матриц архива"),
    "task.complete": ("Record verified completion", "завершить задачу свидетельство"),
    "resources.preview": ("Preview record edits", "групповая правка предпросмотр записей"),
    "resources.apply": ("Apply record edits", "применить изменения записей"),
    "design.audit": ("Audit screen layouts", "макет компоненты перекрытия Pencil"),
    "journey.check": ("Check journey recovery", "CJM ожидание восстановление"),
    "ask": ("Find project, code or guide sources", "поиск найти основания"),
    "catalog": ("Discover operations", "каталог команды"),
    "next": ("Choose the next task", "очередь следующая задача"),
    "action": ("Check action prerequisites", "проверить действие"),
    "readiness": ("Check task readiness", "готовность задачи"),
    "dependencies": ("Inspect task dependencies", "зависимости задач"),
    "coverage": ("Find coverage gaps", "покрытие пробелы"),
    "glossary": ("Audit terms", "глоссарий термины"),
    "incoming": ("Find inbound links", "входящие ссылки"),
    "questions": ("Record interview questions", "записать вопросы"),
    "question_plan": ("Review an interview block", "проверить вопросы"),
    "show_interview": ("Show an interactive diagram for a question", "показать схему для вопроса"),
    "resource": ("Create a task, requirement or QA case", "создать задачу требование"),
    "resource_edit": ("Read or update a record", "изменить задачу"),
    "matrix": ("Trace scenarios to tests", "матрица сценарии"),
    "report": ("Read a project report", "отчёт проекта"),
    "context": ("Read task context", "контекст задачи"),
    "handoff": ("Prepare an assignment", "передать поручение"),
    "config.check": ("Check project configuration", "настройки"),
    "ids.export": ("Export assigned IDs", "экспорт номеров"),
    "ids.compare": ("Compare ID inventories", "сравнить номера"),
    "move.preview": ("Preview a record move", "просмотр переноса"),
    "move.apply": ("Apply a reviewed move", "перенести запись"),
    "bundle.create": ("Create linked records", "создать комплект"),
    "project.init": ("Initialize project maps", "создать карты"),
    "transaction.recover": (
        "Recover interrupted writes",
        "восстановление документов recovery",
    ),
    "test_run": ("Run an authorized suite", "запустить тесты"),
    "test.plan": ("Read the test plan", "план тестирования"),
    "test.publish_preview": (
        "Preview publication",
        "save test report сохранить протокол тестирования",
    ),
    "test.publish": (
        "Publish test evidence",
        "save test report сохранить протокол тестирования",
    ),
    "test.report": ("Read test results", "отчёт тестирования"),
    "test.inventory": ("List checks and gaps", "проверки инвентарь"),
    "test.retest": ("Plan a defect retest", "повторить тест"),
    "test.sync_preview": ("Preview card changes", "синхронизация карточек"),
    "test.sync": ("Apply card changes", "синхронизация карточек"),
    "test.status": ("Read build or run status", "статус запуска"),
    "test.render": ("Render a QA card", "лист проверки"),
    "test.reconcile": (
        "Resolve an unknown run outcome",
        "восстановление запуска recovery",
    ),
    "test.record": ("Record observations", "записать наблюдения"),
    "test.import": ("Import test results", "импорт результатов"),
    "summary": ("Summarize verification and blockers", "сводка причины статус пакета"),
}


def example(key):
    import json

    task = {"kind": "task", "path": "openspec/changes/demo/tasks.md"}
    manifest = {
        "format": "spydell-identities/v1",
        "lineage": ["a" * 40],
        "project_path": ".",
        "complete": True,
        "records": [],
    }
    create = dict(task, section="1. Group", text="Retry once.", dependencies=["1.1"])
    values = {
        "change": "retry-save"
        if key.startswith("test.") or key == "test_run"
        else "records",
        "task": "1.2",
        "build": "build-18",
        "from_build": "build-18",
        "revision": "<revision>",
        "expected": "<expected>",
        "version": "<version>",
        "question": "Retry?",
        "title": "Review",
        "questions": [{"text": "Which checks can run together?",
                       "diagram": {"steps": ["Order", ["Address", "Payment"], "Delivery"]}}],
        "action": "spec",
        "source": "catalog",
        "stage": "plan",
        "left": manifest,
        "right": manifest,
        "plan": {"groups": [{"count": 1, "difficulty": "simple"}]},
        "paths": ["docs/.spydell/records/map.md"],
        "resources": [create],
        "matrix": [],
        "request": {
            "kind": "requirement",
            "change": "demo",
            "id": "T10",
            "source": "openspec/changes/demo/specs/core/spec.md",
            "destination": "openspec/changes/demo/specs/new/spec.md",
            "section": "ADDED Requirements",
        },
        "resource": dict(task, mode="read", id="1.1")
        if key == "resource_edit"
        else create,
        "environment": "lab-chromium",
        "suite": "regression",
        "request_id": "run-1",
        "path": "result.json",
        "cleanup": "passed",
        "outcome": "failed",
        "proof": "run-log",
    }
    entry = REGISTRY[key]
    args = {k: values.get(k, k + "-1") for k in entry.schema["required"]}
    if key in ("resource", "resource_edit", "bundle.create"):
        args["change"] = "demo"
    if key == "journey.check":
        args["steps"] = [dict(id="save", mode="sync", result="saved", ui=False, qa="Q1")]
    if key == "matrices.check":
        args["changes"] = ["records", "retry-save"]
    if key == "matrices.compare":
        snapshot = dict(change="records", planning="/project", revision="a"*64, rows=[],
                        operation="matrix", scope="change",
                        complete=False, issues=["missing scenario"], unlinked_qa_cases=[])
        args["pairs"] = [dict(before=snapshot, after=snapshot)]
    if key == "task.complete":
        args.update(decision="verified", evidence="acceptance.md#retry", revision="a"*64, source_revision="b"*64)
    if key in ("resources.preview", "resources.apply"):
        item = dict(task, id="1.1", mode="read")
        if key == "resources.apply":
            item.update(mode="update", revision="a"*64, replacements=[{"old":"once", "new":"twice"}])
            args["expected"] = "b"*64
        args.update(change="demo", resources=[item])
    if key == "questions":
        args["question"] = "Retry?"
    if key == "test.status":
        args["build"] = values["build"]
    if key == "test.render":
        args.update(case="Q01", recipient="agent")
    if key == "test.retest":
        args.update(
            build="build-19",
            run_id="lab-42",
            attempt_id="a2",
            defect="bug-1",
            owner="editor",
        )
    if key in ("test.publish_preview", "test.publish"):
        args["selection"] = json.dumps(
            [
                {
                    "check_id": check,
                    "stage": "integrated",
                    "environment": values["environment"],
                    "run_id": "lab-42",
                    "attempt_id": attempt,
                    "reason": "Verified",
                }
                for check, attempt in (("test_retry_e2e", "a1"), ("Q01", "a2"))
            ],
            separators=(",", ":"),
        )
    if key == "test.reconcile":
        args["version"] = 1
    if key == "test.import":
        args.update(source="ci", path="run.json")
    if key == "catalog":
        args["stage"] = "plan"
    if entry.tool == "execute":
        return {"operation": key, "arguments": args}
    return args


def row(key, allowed):
    entry = REGISTRY[key]
    args = example(key)
    value = dict(
        operation=key, tool=entry.tool, label=LABELS[key][0], effect=entry.effect
    )
    if key == "resource_edit":
        from .mcp_access import RULES

        value["allowed"] = [
            rule.removeprefix("resource_edit.")
            for rule in RULES
            if rule.startswith("resource_edit.")
            and allowed(
                key,
                dict(resource=dict(mode=rule.split(".")[1], kind=rule.split(".")[2])),
            )
        ]
        if not value["allowed"]:
            value["restricted"] = True
    elif key in ("resources.preview", "resources.apply"):
        from .mcp_access import batch_kinds

        value["allowed"] = batch_kinds(allowed, key)
        if not value["allowed"]:
            value["restricted"] = True
    elif entry.effect == "run":
        value["requires"] = "suite and environment grant"
    elif not allowed(key, args.get("arguments", args)):
        value["restricted"] = True
    return value


def discover(args, allowed, scope):
    stage, step = args.get("stage"), args.get("step")
    key = args.get("operation")
    text = args.get("question", "").casefold().strip()
    if not any((key, stage, step, text)):
        raise ValueError("invalid_arguments")
    matches = [
        name
        for name in STEPS
        if (not stage or name.split(".")[0] == stage)
        and (not step or name.split(".")[1] == step)
    ]
    keys = list(dict.fromkeys(k for name in matches for k in STEPS[name]))
    if key:
        if key not in REGISTRY:
            raise ValueError("unknown_operation")
        if key not in keys or text or "cursor" in args:
            raise ValueError("invalid_arguments")
        op = REGISTRY[key]
        return dict(
            row(key, allowed),
            schema=op.schema,
            contract=op.version,
            example=example(key),
        )
    if text:
        words = re.findall(r"\w+", text)
        if not words:
            raise ValueError("invalid_arguments")

        def score(k):
            haystack = " ".join([k, *LABELS[k]]).casefold()
            return sum(w in haystack for w in words)

        ranked = sorted(keys, key=lambda k: (-score(k), k))
        keys = [k for k in ranked if score(k) and score(k) == score(ranked[0])]
    if not matches or (not text and (not step or len(matches) > 1)):
        items = [
            dict(stage=s, step=t)
            for s, t in (n.split(".") for n in (matches or STEPS))
            if matches or not stage or s == stage
        ]
    else:
        items = [row(k, allowed) for k in keys]
    return page(items, args, [scope, [op.version for op in REGISTRY.values()]])
