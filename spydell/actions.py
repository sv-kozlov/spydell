"""Action-scoped observations, without permissions or side effects."""

import re
from pathlib import Path

from .graph import analyze
from .acceptance import analysis_for
from .readiness import assess, missing_deltas, qa_plan_issues, revision
from .trace import EVIDENCE_SCOPE, evidence

GUIDES = {
    "explore": "dialogue",
    "spec": "preparation",
    "update": "reconcile",
    "tasks": "tickets",
    "implement": "execution",
    "verify": "verification",
    "finish": "finish",
}

# Legacy display names remain valid queries. Resolve them through the installed
# index just like English titles and slugs, never as caller-supplied paths.
METHOD_ALIASES = {
    "триз": "triz",
    "системный анализ": "systems",
    "проектирование агентных систем": "ai-agents",
    "оценка полезности": "evaluator",
    "редактура": "unslop",
}


def add_profiles(names, question):
    for pattern, page in [
        (r"глоссар|термин|язык специфик|glossary|specification language|\bterms?\b", "language"),
        ("вопрос|опрос|решени|диалог|конфликт|question|interview|decision|dialogue|conflict", "dialogue"),
        ("профил|cjm|интерфейс|контракт|архитектур|profile|interface|contract|architecture", "profiles"),
        (r"пользовательск|cjm|экран|\buser\b|screen", "profiles-user"),
        (r"cjm|journey|пользовательск\w*\s+(?:пут|сценари)|пут\w*\s+пользовател", "journeys"),
        (r"системн|инфраструктур|бекенд|\bsystem\b|infrastructure|backend", "profiles-system"),
        ("контракт|договор|protobuf|openapi|contract", "profiles-contract"),
        ("s03", "profiles-s03"),
    ]:
        if re.search(pattern, question, re.IGNORECASE):
            names.append(page)


def guide(action, question):
    """Use only the installed guides, never instructions from the caller's project."""
    directory = Path(__file__).parent / "guides"
    if not directory.exists():
        directory = Path(__file__).resolve().parents[1] / "skills/spydell/references"
    hits, issues = [], []
    names = ["entry", GUIDES[action]]
    query = question.strip().casefold()
    acceptance_plan = query in {"пункты приёмки в плане", "пункты приемки в плане", "acceptance items in the plan"}
    if query in {"engineering", "инженерный справочник"}:
        names = ["engineering"]
    elif query in {"перед каждой задачей", "before each task"}:
        names = ["orchestration"]
    elif re.search(r"(?:тип\w*|размет\w*)\s+ссыл\w*|link (?:types|markup)|spydell:(?:rule|req|evid|nav)\b", query):
        names.append("link-types")
    elif acceptance_plan or re.search(r"пункты\s+при[её]мки\s+в\s+плане|при[её]мк\w*.*волн|волн\w*.*при[её]мк|wave\s+acceptance", query):
        names.append("wave-review")
    elif query in {"методики", "methods"}:
        names.append("methods/index")
    elif re.match(
        r"^(?:пожалуйста,? +)?(?:улучши|перепиши|отредактируй)(?:те)? +(?:этот |эти )?(?:текст[ыа]?|формулировк[уи])\b"
        r"|^(?:please +)?(?:improve|rewrite|polish|edit) +(?:(?:the|this) +)?(?:text|copy|wording)\b",
        query,
    ):
        names.append("methods/unslop/guide")
    elif query.startswith(("методика ", "method ")):
        title = query.split(maxsplit=1)[1]
        title = METHOD_ALIASES.get(title, title)
        index = directory / "methods/index.md"
        if index.is_file() and not index.is_symlink() and not index.parent.is_symlink():
            for label, slug in re.findall(
                r"\[([^\]\n]+)\]\(([a-z-]+)/guide\.md\)",
                index.read_text(encoding="utf-8"),
            ):
                if title in (label.casefold(), slug):
                    names.append(f"methods/{slug}/guide")
                    break
            else:
                issues.append("Неизвестная методика. Запросите «методики».")
        else:
            issues.append("Нет указателя методик")
    else:
        add_profiles(names, question)
    if "journeys" in names and re.search(r"шаблон|template", query):
        names.append("journey-template")
    for name in dict.fromkeys(names):
        file = directory / (name + ".md")
        path = f"skills/spydell/references/{name}.md"
        if name == "journey-template":
            path = "skills/spydell/assets/journey-template.md"
            if directory.name != "guides":
                file = directory.parent / "assets/journey-template.md"
        if not file.is_file() or file.resolve() != file.absolute():
            issues.append("Нет оригинала " + path)
            continue
        body = file.read_text(encoding="utf-8")
        for section in re.finditer(r"(?ms)^#{1,2} .*?(?=^#{1,2} |\Z)", body):
            if name == "orchestration" and not section[0].startswith(
                ("## Before each task\n", "## Assigning work\n",
                 "## Перед каждой задачей\n", "## Раздача работы\n")
            ):
                continue
            if (name == "wave-review" and acceptance_plan
                    and not section[0].startswith(("## Acceptance items in the plan\n", "## Пункты приёмки в плане\n"))):
                continue
            hits.append(
                {
                    "path": path,
                    "line": body.count("\n", 0, section.start()) + 1,
                    "text": section[0].strip(),
                    "required": True,
                    "kind": "guide",
                }
            )
        if not any(h["path"] == path for h in hits):
            issues.append("Пустой справочник " + path)
    return hits, issues


def planning(state, action):
    directory, cli = state.directory, state.apply
    artifacts = {a["id"]: a["status"] for a in state.status["artifacts"]}
    issues = []
    if state.schema == "spydell" and (
        artifacts.get("qa-plan") == "done" or action == "tasks"
    ):
        issues.extend(qa_plan_issues(directory))
    missing = missing_deltas(state)
    issues.extend(f"Нет спецификации {f}" for f in missing)
    pending = [k for k, v in artifacts.items() if v not in {"done", "skipped"}]
    if action == "tasks":
        issues.extend(f"Сначала завершить {k}" for k in pending if k != "tasks")
        if cli.get("unavailableTrackingFiles"):
            issues.append("Недоступен учёт задач")
    result = {
        "cli": cli["state"],
        "missing_specs": missing,
        "issues": issues,
        "artifacts": artifacts,
        "pending": pending,
        "revision": revision(directory),
    }
    if (
        action == "tasks"
        and cli.get("tasks")
        and not cli.get("unavailableTrackingFiles")
    ):
        graph = analyze(cli["tasks"], directory=directory)
        result["dependencies"] = graph["dependencies"]
        issues.extend(graph["issues"])
    return result


def check(state, action, task=None, proposed=None, build=None, selection=None, *, analysis=None, observations=None):
    if action in ("explore", "spec", "update", "tasks"):
        result = planning(state, action)
    else:
        analysis = analysis or analysis_for(state)
        result = assess(
            state,
            analysis=analysis,
            task=task or proposed,
            proposed=proposed,
            build=build,
            selection=selection,
            consider_trial=action == "implement",
        )
        if (
            action == "implement"
            and (task or proposed)
            and not state.apply.get("unavailableTrackingFiles")
        ):
            from .execution import checkpoint

            result["checkpoint"] = checkpoint(state, task or proposed)
            if not result["checkpoint"]:
                result.pop("trial", None)
        if action in ("verify", "finish"):
            proof = (
                evidence(state.directory, result["revision"], build, index=analysis.index, details=result, observations=observations)
                if state.schema == "spydell"
                else []
            )
            if state.schema == "spydell" and not build:
                proof.append("Не указана проверяемая сборка для сверки свидетельств")
            if result.get("focus", {}).get("phase") == "verify_mvp":
                proof = list(dict.fromkeys(proof + result["focus"]["proof_issues"]))
            result["evidence_issues"] = proof

            if (
                action == "finish"
                and state.apply["taskTrackingConfigured"]
                and result["cli"] != "all_done"
            ):
                result["issues"].append("Список задач не завершён")
            if selection and action == "finish":
                if not selection["epics"]:
                    result["issues"].append("Пакет вне активной очереди проекта")
                for key, item in selection["epics"].items():
                    if item["waiting_for"]:
                        result["issues"].append(
                            f"{key} — требуется " + ", ".join(item["waiting_for"])
                        )
            if action == "finish" and proof:
                result["issues"].append("Нет полного подтверждения результатов")
    if action in ("verify", "finish"):
        result["evidence_scope"] = EVIDENCE_SCOPE
        result["evidence_complete"] = (
            state.schema == "spydell"
            and state.valid
            and not result["evidence_issues"]
            and not result["issues"]
            and not result["blockers"]
        )
    result.update(
        action=action,
        authorized=False,
        schema=state.schema,
        change=state.directory.name,
        strict_valid=state.valid,
        manual=[
            "поручение и полномочия",
            "смысл критериев и исключений",
            "независимость и актуальность свидетельств",
        ],
    )
    if action == "implement":
        lifecycle_error = state.apply.get("lifecycleError")
        if lifecycle_error:
            result["lifecycle_error"] = lifecycle_error
            result["issues"].append("OpenSpec: некорректная конфигурация lifecycle; исправьте и повторите допуск")
            result["candidates"] = []
            result.pop("trial", None)
        elif lifecycle := state.apply.get("lifecycle"):
            # Actions remain agent guidance; reading them executes nothing and grants no permissions.
            result["lifecycle"] = lifecycle
            result["manual"].append("действия lifecycle выполнять по правилам проекта и текущим полномочиям")
        # OpenSpec may report ready even when the dependency graph is invalid.
        if result["issues"] or (
            (task or proposed) and (task or proposed) not in result["candidates"]
        ):
            if "trial" in result:
                result["next"] = (
                    "Продолжай проверку готового сценария. Для порученного исправления открой "
                    "skills/spydell/references/execution.md, раздел «Trial edit». "
                    "Обоснуй независимость от ожидаемых задач. Если условия соблюдены, "
                    "исправь дефект в изолированной копии и повтори проверку. "
                    "Изменение проекта, интеграция и отметка задачи заблокированы."
                )
            else:
                result["next"] = (
                    "СТОП для правок и отметки задачи. Устрани препятствия и повтори проверку допуска. "
                    "Если поручена проверка готовой сборки, продолжай независимые проверки сейчас. "
                    "Перед ответом для каждого критерия предъяви наблюдение или конкретное "
                    "препятствие самой проверке. Запрет правок сам по себе ей не мешает."
                )
        specs = state.apply.get("contextFiles", {}).get("specs", [])
        has_delta = any(
            item["id"] == "specs" and item["status"] != "skipped"
            for item in state.status["artifacts"]
        )
        source = "критерии в документах действующей схемы"
        if has_delta:
            location = "specs/"
            if len(specs) == 1 and Path(specs[0]).is_relative_to(state.directory):
                location = str(Path(specs[0]).relative_to(state.directory))
            source = f"сценарий в openspec/changes/{state.directory.name}/{location} от корня планирования"
        result["manual"].append(
            f"До вывода о готовности прочитать {source} и сверить с применимым "
            "контрактом. Расхождение блокирует задачу даже при ready."
        )
        # Keep the next step visible even when the issue list fills the console.
        result = {
            "next": result["next"],
            **({"trial": result["trial"]} if "trial" in result else {}),
            "final_check": (
                "В полном цикле после QA и разбора trial, даже при блокировке, выполни "
                f"spydell check action --action verify --change {state.directory.name}"
                ". Добавь --build с фактической сборкой, если она известна."
            ),
            **result,
        }
    elif action == "verify":
        fields = ("strict_valid", "evidence_complete", "progress")
        summary = {k: result[k] for k in fields if k in result}
        result = {**summary, **result}
    return result


def pending_artifacts(state):
    return [
        a for a in state.status["artifacts"] if a["status"] not in ("done", "skipped")
    ]


def next_step(state, build=None, selection=None, *, analysis=None):
    """Select one next step from this snapshot. Only the lead changes progress."""
    from .compat import skill_issue
    from .execution import checkpoint
    from .focus import batch
    from .state import StateError, stamp

    before = stamp(state.directory) if state.files is None else None
    cli = state.apply
    pending = pending_artifacts(state)
    step, task, artifact = "blocked", None, None
    if pending:
        available = next((a for a in pending if a["status"] == "ready"), None)
        artifact = available["id"] if available else None
        action = "tasks" if artifact == "tasks" else "spec"
        result = check(state, action)
        if selection:
            result["project"] = selection
        from . import constraints

        if reason := constraints.hold(state.directory) or (selection or {}).get("hold"):
            result["issues"].append(reason)
            artifact = None
        elif archives := constraints.archives(state.directory):
            reason = "Требуется архив " + ", ".join(archives)
            artifact = None
        elif selection and selection["step"] == "blocked":
            reason = selection["reason"]
            artifact = None
        elif artifact and (not result["issues"] or artifact == "specs"):
            step = action
            reason = f"Подготовить {available.get('outputPath') or artifact}."
        else:
            reason = "Устранить препятствия в документах пакета."
    else:
        done = cli["state"] == "all_done"
        result = check(
            state, "verify" if done else "implement", build=build, selection=selection, analysis=analysis
        )
        if result["issues"]:
            if result.get("review_issue") and result["issues"] == [
                result["review_issue"]
            ]:
                step = "review"
            reason = result["issues"][0]
        elif done and (result["candidates"] or result["blocked"]):
            reason = "Статус OpenSpec расходится со списком задач."
        elif (
            selection
            and not selection["batch"]
            and not (done and selection["step"] == "focus")
        ):
            step, reason = selection["step"], selection["reason"]
        elif result.get("focus", {}).get("phase") == "verify_mvp" and not (
            selection and selection["batch"]
        ):
            step = "verify"
            reason = result["focus"]["proof_issues"][0]
        elif not done and not result.get("focus") and len(result["candidates"]) > 1:
            step = "focus"
            reason = "Несколько доступных задач. Сверить цель эпика и выбрать ближайший сквозной результат."
        elif not done and result["candidates"]:
            chosen, waiting = batch(cli["tasks"], result["candidates"])
            if selection:
                waiting.update(selection["waiting"])
            checkpoints = {n: checkpoint(state, n) for n in chosen}
            if any(not cp or cp["done"] for cp in checkpoints.values()):
                raise StateError("Не удалось подтвердить открытую задачу")
            task = chosen[0] if len(chosen) == 1 else None
            result.update(batch=chosen, waiting=waiting, checkpoints=checkpoints)
            step = "implement"
            reason = "Сверить сценарии и контракты. Перед параллельной записью подтвердить независимость областей."
        elif result["blockers"]:
            reason = next(iter(result["blockers"].values()))[0]
        elif done:
            step = "verify"
            if state.schema != "spydell":
                reason = "Проверить приёмку по правилам действующей схемы."
            elif not build:
                reason = "Указать проверяемую сборку через --build."
            elif result["evidence_complete"]:
                step = "finish"
                reason = "Проверить итог и полномочия на завершение пакета."
            else:
                reason = "Проверить недостающие или неактуальные результаты."
        elif (
            result.get("focus", {}).get("phase") == "extensions" and result["deferred"]
        ):
            step = "focus"
            reason = "Сверить результат эпика и выбрать следующую цель."
        else:
            reason = "Нет доступной задачи. Проверить список и ограничения схемы."
    if step != "blocked" and (issue := skill_issue(step)):
        result["issues"].append(issue)
        step, task, reason = "blocked", None, issue
        for field in ("checkpoint", "batch", "checkpoints", "waiting"):
            result.pop(field, None)
        result["candidates"] = []
    state.check_current(before)
    result.pop("action", None)
    result.pop("review_issue", None)
    return dict(
        result, operation="next", step=step, task=task, artifact=artifact, next=reason
    )
