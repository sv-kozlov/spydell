"""Workflow-scoped help. Examples use the supplied change or a disposable project."""

import re
from .mcp_catalog import REGISTRY, STEPS
from .mcp_pages import page

# The English phrase is the public label. Extra terms support native queries.
LABELS = {
    "history.query": ("Project event history and Git navigation", "история журнал маяки слияние события"),
    "history.record": ("Record a reviewed event", "записать событие"),
    "knowledge": ("Derive project knowledge", "знания связи пакет"),
    "git.diff": ("Compare planning changes against Git", "изменения веток влияние"),
    "matrices.check": ("Audit related changes", "матрицы пересечения пакетов"),
    "matrices.compare": ("Compare matrix snapshots", "сравнение матриц архива"),
    "task.complete": ("Record verified completion", "завершить задачу свидетельство отметить выполненной task completion"),
    "resources.preview": ("Preview record edits", "групповая правка предпросмотр записей"),
    "resources.apply": ("Apply record edits", "применить изменения записей"),
    "design.audit": ("Audit screen layouts", "макет компоненты перекрытия Pencil"),
    "journey.check": ("Check journey recovery", "CJM ожидание восстановление"),
    "ask": ("Find project, code or guide sources", "поиск найти основания"),
    "catalog": ("Discover operations", "каталог команды"),
    "next": ("Choose the next task", "очередь следующая задача task_draft"),
    "action": ("Check action prerequisites", "проверить действие"),
    "readiness": ("Check task readiness", "готовность задачи"),
    "dependencies": ("Inspect task dependencies", "зависимости задач"),
    "coverage": ("Find coverage gaps", "покрытие покрытия пробелы требований"),
    "glossary": ("Audit terms", "глоссарий термины"),
    "incoming": ("Find inbound links", "входящие ссылки"),
    "questions": ("Record interview questions", "записать вопросы"),
    "question_plan": ("Review an interview block", "проверить вопросы"),
    "show_interview": ("Ask a visual question", "показать схему изображение график для вопроса"),
    "resource": ("Create a task, requirement or QA case", "создать задачу требование"),
    "resource_edit": ("Read or update a record", "изменить задачу"),
    "matrix": ("Trace scenarios to tests", "матрица матрице матрицу сценарии связи требований проверки qa"),
    "report": ("Read a project report", "отчёт отчёте проекта qa"),
    "context": ("Read task context", "контекст задачи"),
    "handoff": ("Prepare an assignment", "передать поручение"),
    "config.check": ("Check project configuration", "настройки"),
    "ids.export": ("Export assigned IDs", "экспорт номеров"),
    "ids.compare": ("Compare ID inventories", "сравнить номера"),
    "move.preview": ("Preview a record move", "просмотр переноса"),
    "move.apply": ("Apply a reviewed move", "перенести запись"),
    "bundle.create": ("Create linked records", "создать комплект"),
    "project.init": ("Initialize project maps", "создать карты"),
    "dashboard.open": ("Open live dashboard", "открыть открой дашборд дашборда"),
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


def example(key, change=None):
    import json

    demo = change or "demo"
    task = {"kind": "task", "path": f"openspec/changes/{demo}/tasks.md"}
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
            "change": demo,
            "id": "T10",
            "source": f"openspec/changes/{demo}/specs/core/spec.md",
            "destination": f"openspec/changes/{demo}/specs/new/spec.md",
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
    if key == "history.query":
        args["action"] = "list"
    if key == "history.record":
        args["event"] = dict(format="spydell.event/v1", id="EVT-00000000-0000-4000-8000-000000000001",
                             initiative="orders", occurred_at="2026-01-01T00:00:00Z", kind="decision",
                             summary="Retain replay support", refs=[dict(kind="task", change=demo, id="1.1")])
    if key in ("resource", "resource_edit", "bundle.create"):
        args["change"] = demo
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
        args.update(change=demo, resources=[item])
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
    if change and "change" in entry.schema["properties"]:
        args["change"] = change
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


def _search(keys, text):
    """Prefer a named operation or a specific goal over shared words like task."""
    if text in keys:
        return [text], None
    words = set(re.findall(r"\w+", text.replace("ё", "е")))
    if not words:
        raise ValueError("invalid_arguments")

    def mentions(*prefixes):
        return any(word.startswith(prefixes) for word in words)

    if "task_draft" in words:
        return (["next"] if "next" in keys else []), "task_draft is a field of next for a blocked change, not a separate operation."
    if (text in ("answer", "decision", "ответ", "решение")
            or (mentions("answer", "ответ") and mentions("interview", "question", "интервью", "вопрос"))):
        return [], "Follow spydell-grilling to record answers in the map. questions only records questions."

    if mentions("приемк", "сборк", "build", "acceptance") and mentions(
        "почему", "меша", "блокир", "заблокир", "причин", "прошл", "why", "block", "fail"
    ):
        intent = "summary"
    elif mentions("покрыт", "coverage") and mentions("пробел", "пропуск", "нет", "gap", "missing", "требован"):
        intent = "coverage"
    elif mentions("связ", "затрон", "impact", "trace") and mentions("задач", "требован", "решени", "task", "decision", "requirement"):
        intent = "matrix"
    elif mentions("отчет", "report") and mentions("qa", "проверк", "case"):
        intent = "report"
    elif mentions("задач", "task") and mentions("блокир", "заблокир", "blocked", "готовност"):
        intent = "readiness"
    elif mentions("созда", "добав", "запис", "create", "add") and mentions(
        "несколько", "набор", "пакетом", "сразу", "multiple", "batch", "several"
    ) and mentions("задач", "требован", "сценари", "проверк", "task", "requirement", "case", "qa"):
        intent = "bundle.create"
    elif mentions("задач", "task") and mentions("заверш", "выполненн", "complete", "completion"):
        intent = "task.complete"
    else:
        intent = None
    if intent in keys:
        return [intent], None

    scores = {}
    for key in keys:
        terms = " ".join([key, *LABELS[key]]).casefold().replace("ё", "е")
        scores[key] = len(words.intersection(re.findall(r"\w+", terms)))
    best = max(scores.values(), default=0)
    return sorted(k for k in keys if best and scores[k] == best), None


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
            example=example(key, args.get("change")),
        )
    hint = None
    if text:
        keys, hint = _search(keys, text)
    if not matches or (not text and (not step or len(matches) > 1)):
        items = [
            dict(stage=s, step=t)
            for s, t in (n.split(".") for n in (matches or STEPS))
            if matches or not stage or s == stage
        ]
    else:
        items = [row(k, allowed) for k in keys]
        if text and len(keys) == 1 and args.get("change"):
            items[0]["example"] = example(keys[0], args["change"])
    result = page(items, args, [scope, [op.version for op in REGISTRY.values()]])
    if hint:
        result["hint"] = hint
    return result
