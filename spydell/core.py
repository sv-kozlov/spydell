"""One allowlist and dispatcher for both transports."""

import re
from pathlib import Path
from threading import Lock

from .actions import GUIDES, check, guide, next_step
from .assignments import ACTIONS, PROFILE_LIST, TASK_FIELDS
from .compat import runtime_issue, skill_issue
from .context import Answers, compare, digest
from .contracts import Contracts
from .index import Index
from .readiness import assess, missing_deltas, revision
from .state import Project, identifier
from .trace import evidence, inspect

TEXT = {"type": "string", "minLength": 1}
FLAG = {"type": "boolean"}
VIEWS = ("matrix", "report", "context", "handoff")
SCHEMAS = {
    "init": {"type": "object", "additionalProperties": False, "properties": {}, "required": []},
    "ids_export": {"type": "object", "additionalProperties": False, "properties": {}, "required": []},
    "config_check": {"type": "object", "additionalProperties": False, "properties": {}, "required": []},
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
            "full": FLAG,
            "defer_evidence": FLAG,
            "include_evidence": {**FLAG, "description": "Прочитать источники spydell:evid при поиске"},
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
        "if": {"properties": {"operation": {"enum": ["next", "questions"]}}},
        "else": {"required": ["change"]},
        "properties": {
            "operation": {
                "type": "string",
                "enum": [
                    "next",
                    "readiness",
                    "dependencies",
                    "coverage",
                    "action",
                    "incoming",
                    "questions",
                    "resource",
                    "resource_edit",
                    *VIEWS,
                ],
            },
            "brief": {
                **TEXT,
                "description": "Цель для краткой сверки проекта до утверждения очереди",
            },
            "profiles": {**PROFILE_LIST, "description": "Профили поручения для context или handoff"},
            "include_instructions": {**FLAG, "description": "Вложить инструкции вместо одних ссылок"},
            "restore_context": {**FLAG, "description": "Восстановить context или handoff после сжатия, даже если передана прежняя версия"},
            "goal": {**TEXT, "description": "Текущая цель поручения для context или handoff"},
            "criterion": {**TEXT, "description": "Как проверить результат поручения"},
            "constraints": {**TEXT, "description": "Ограничения текущего поручения"},
            "change": TEXT,
            "action": {"type": "string", "enum": [*GUIDES, "plan"]},
            "paths": {"type": "array", "items": TEXT},
            "question": {**TEXT, "description": "Готовый текст вопроса для записи"},
            "references": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["label", "target", "type"], "properties": {
                    "label": TEXT, "target": TEXT,
                    "type": {"type": "string", "enum": ["rule", "req", "evid", "nav"]}}}},
            "questions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["text"], "properties": {"text": TEXT,
                    "references": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                        "required": ["label", "target", "type"], "properties": {
                            "label": TEXT, "target": TEXT,
                            "type": {"type": "string", "enum": ["rule", "req", "evid", "nav"]}}}}}}},
            "resource": {"type": "object", "description": "Запись задачи, требования или проверки",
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
                            "type": {"type": "string", "enum": ["rule", "req", "evid", "nav"]}}}},
                    "scenario": {"type": "object", "additionalProperties": False, "required": ["title", "when", "then"],
                        "properties": {"title": TEXT, "when": TEXT, "then": TEXT}},
                    "case": {"type": "object", "additionalProperties": False,
                        "required": ["role", "preconditions", "actions", "expected", "observed", "scenario", "executor"],
                        "properties": {key: TEXT for key in ("role", "preconditions", "actions", "expected", "observed", "scenario", "executor")}}}},
            "task": TEXT,
            "proposed": TEXT,
            "build": TEXT,
            "case": TEXT,
            "section": {"type": "string", "enum": ["technical", "qa"]},
            "session": TEXT,
            "recipient": TEXT,
            "previous": TEXT,
        },
    },
}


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
    if name == "execute":
        op = args["operation"]
        if "brief" in args and (op != "next" or "change" in args):
            raise ValueError("Краткая сверка доступна только для next всего проекта")
        if "goal" in args and op not in ("context", "handoff"):
            raise ValueError("Укажите goal только для context или handoff")
        if {"criterion", "constraints"} & args.keys() and not ({"goal", "brief"} & args.keys()):
            raise ValueError("Для критерия и ограничений укажите goal или brief")
        if op not in ("next", "questions") and "change" not in args:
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
        if {"case", "section"} & args.keys() and op != "report":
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
        if (op in ("incoming", "questions")) != ("paths" in args) or args.get("paths") == []:
            raise ValueError("Укажите старый адрес только для incoming")
        if (
            {"task", "proposed"} & args.keys()
            and op not in ("readiness", "dependencies", *VIEWS)
            and args.get("action") != "implement"
        ):
            raise ValueError("Номер допустим при проверке исполнения")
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


class Reader:
    def __init__(self, project: Project):
        self.project = project
        self.answers = Answers()
        self.indexes = {}
        self.lock = Lock()

    def call(self, name, args):
        validate(name, args)
        with self.lock:
            if (name != "ask" or args.get("source") == "guide") and (
                issue := runtime_issue()
                or (args.get("action") and skill_issue(args["action"]))
            ):
                return {"issues": [issue], "authorized": False, "complete": False}
            if name == "ask":
                return self.ask(**args)
            if name == "init":
                from .initialize import initialize

                return initialize(self.project)
            if name == "ids_export":
                from .identities import export

                return export(self.project)
            if name == "config_check":
                from .doctor import openspec_config

                return openspec_config(self.project)
            if name == "bundle_create":
                from .bundle import create

                return create(self.project, args['change'], args['resources'], args['matrix'])
            if name == "transaction_recover":
                from .transaction import recover

                return recover(self.project)
            if name in ("move_preview", "move_apply"):
                from .relocate import run

                return run(self.project, args['request'], args.get('version'))
            if name == "ids_compare":
                from .identities import compare as compare_identities

                return compare_identities(args["left"], args["right"])
            return self.execute(**args)

    def execute(
        self,
        operation,
        change=None,
        task=None,
        proposed=None,
        action=None,
        paths=None,
        build=None,
        **options,
    ):
        if operation == "resource_edit":
            from .resource_editor import edit

            return edit(self.project, change, options["resource"])
        if operation == "resource":
            from .resource_writer import write

            return write(self.project, change, options["resource"])
        if operation == "questions":
            from .question_resources import record, record_batch

            if "questions" in options:
                return record_batch(self.project, paths[0], options["questions"])
            return record(self.project, paths[0], options["question"], options.get("references", []))
        if operation == "incoming":
            from .verification import incoming

            return incoming(self.project, change, paths)
        selection = None
        states = {}
        if operation in (
            "next",
            "context",
            "handoff",
            "readiness",
            "dependencies",
        ) or action in ("implement", "finish"):
            from .priorities import configured, for_change, schedule

            if not change or configured(self.project):
                sources = {} if "brief" in options else None
                queue, states = schedule(self.project, build, sources=sources)
                if not change:
                    if "brief" in options:
                        from .brief import summarize

                        return summarize(
                            self.project, queue, options["brief"], build, sources,
                            criterion=options.get("criterion"),
                            constraints=options.get("constraints"),
                        )
                    return queue
                selection = for_change(queue, change)
        state = states.get(change) or self.project.read(change)
        if operation == "next":
            from .discovery import project_goal

            declared = project_goal(self.project.planning, change)
            if declared["status"] == "conflict":
                raise ValueError(f"Расходятся цели проекта: {declared['candidates']}")
            result = next_step(state, build, selection)
            if not selection and "focus" not in result:
                result["project_goal"] = declared
            if selection and result["step"] == "blocked":
                from .discovery import task_draft

                if draft := task_draft(state, selection):
                    result["task_draft"] = draft
            return result
        if operation in VIEWS:
            from .artifacts import derive

            return derive(
                self.project,
                state,
                operation,
                action=action,
                task=task,
                build=build,
                selection=selection,
                **options,
            )
        if operation == "action":
            result = check(state, action, task, proposed, build, selection)
            if action in ("implement", "verify", "finish"):
                from .project_guidance import collect

                source = "archive" if action == "finish" else "apply"
                payload = self.project._json("instructions", "archive", "--change", change) if source == "archive" else state.apply
                if source == "archive" and payload.get("changeName") != change:
                    raise ValueError("OpenSpec вернул инструкции архивирования другого пакета")
                hits, issues = collect(payload, source)
                if source == "archive" and payload.get("lifecycleError"):
                    result["lifecycle_error"] = payload["lifecycleError"]
                    issues.append("OpenSpec: некорректная конфигурация lifecycle для архивирования")
                elif source == "archive" and payload.get("lifecycle"):
                    result["archive_lifecycle"] = payload["lifecycle"]
                    result["manual"].append("действия lifecycle архивирования проверить по текущим полномочиям")
                key = (str(self.project.root), str(self.project.planning), self.project.store or "-", change,
                       "project-guidance", source, action, task or "-", proposed or "-", build or "-",
                       options.get("session") or "", options.get("recipient") or "")
                prior = self.answers.cache.get((key, options.get("previous"))) if options.get("previous") else None
                rendered = self.answers.render(key, hits, issues, budget=1800,
                                               previous=options.get("previous"), full=True, auto_page=False)
                if prior is not None:
                    old = {(path, line): fingerprint for path, line, fingerprint in prior}
                    replaced = [{"path": hit["path"], "line": hit["line"]} for hit in hits
                                if (hit["path"], hit["line"]) in old
                                and old[(hit["path"], hit["line"])] != digest(hit)]
                    if replaced:
                        rendered["replaced"] = replaced
                result["project_guidance"] = rendered
                if not rendered["complete"]:
                    result["issues"].extend(i for i in rendered["issues"] if i not in result["issues"])
                    result["candidates"] = []
                    result.pop("trial", None)
                    result["next"] = "СТОП: повторите чтение проектных правил OpenSpec."
                    result["complete"] = False
                    if "evidence_complete" in result:
                        result["evidence_complete"] = False
            state.check_current()
            return result
        if operation == "coverage":
            from .trace import EVIDENCE_SCOPE

            version = revision(state.directory)
            issues = inspect(state.directory)
            issues.extend(f"Нет спецификации {f}" for f in missing_deltas(state))
            proof = evidence(state.directory, version, build)
            structure = state.valid and not issues
            return {
                "change": change,
                "cli": state.apply["state"],
                "revision": version,
                "structure_valid": structure,
                "issues": issues,
                "evidence_complete": structure and not proof,
                "evidence_scope": EVIDENCE_SCOPE,
                "evidence_issues": proof,
                "authorized": False,
            }
        result = assess(
            state,
            task=task or proposed,
            proposed=proposed,
            include_tree=operation == "dependencies",
            build=build,
            selection=selection,
        )
        if operation == "dependencies":
            from .graph import analyze

            if result["mode"] not in ("unknown", "not_applicable"):
                graph = analyze(
                    state.apply["tasks"], proposed, directory=state.directory
                )
                result["dependencies"] = {
                    k: v
                    for k, v in graph["dependencies"].items()
                    if not task or k == task
                }
                result["graph_issues"] = graph["issues"]
                if graph["mode"] == "legacy":
                    result["unconfirmed"] = [
                        n for n in graph["unconfirmed"] if not task or n == task
                    ]
        return result

    def ask(
        self,
        question,
        change=None,
        history=False,
        paths=None,
        full=False,
        session=None,
        recipient=None,
        previous=None,
        budget=1800,
        limit=None,
        cursor=None,
        action="inspect",
        version=None,
        source="planning",
        defer_evidence=False,
        include_evidence=False,
    ):
        project = self.project
        if source == "guide":
            hits, issues = guide(action, question)
            key = (
                str(project.root),
                str(project.planning),
                project.store,
                source,
                action,
                question,
                session,
                recipient,
            )
            result = self.answers.render(
                key,
                hits,
                issues,
                budget=budget,
                limit=limit,
                cursor=cursor,
                previous=previous,
                auto_page=False,
            )
            result.update(source=source, authorized=False)
            return result
        root = project.root if source == "code" else project.planning
        if source == "planning" and (project.store or change):
            project.context()
        if root not in self.indexes:
            self.indexes[root] = Index(root)
        result = self.indexes[root].search(
            question, change=change, history=history, paths=paths, full=full,
            defer_evidence=defer_evidence or (
                action == "inspect" and not full and not include_evidence
            ),
        )
        hits = result["hits"]
        issues = result["issues"]
        notes = result["notes"]
        if not full and (not paths or result["contracts"]):
            extra = Contracts(root).search(
                question, change=change, history=history, paths=result["contracts"]
            )
            if extra["hits"]:
                issues = [err for err in issues if not err.startswith("Нет совпадений")]
                hits.extend(extra["hits"])
            for path, types in result.get("contract_link_types", {}).items():
                for hit in extra["hits"]:
                    if hit["path"] == path:
                        hit["link_types"] = types
                issues.append(
                    f"{path} — типизированный контракт разобран выборочно; "
                    "необходимую область проверьте по оригиналу"
                )
            issues.extend(extra["issues"])
            notes.extend(extra["notes"])
        # Bind continuations to all current project instructions, even if they did
        # not match the question. Include applicable, explicit API source rules.
        rule_files = self.indexes[root].rules()
        if any(h["kind"] == "contract" for h in hits):
            for file, body in rule_files.items():
                for number, line in enumerate(body.splitlines(), 1):
                    if re.match(
                        r"^(?:[-*]\s*)?(?:источник API|API source)\s+",
                        line,
                        re.IGNORECASE,
                    ):
                        hits.append(
                            {
                                "path": file,
                                "line": number,
                                "text": line,
                                "required": True,
                                "kind": "rule",
                            }
                        )
        if not hits and not issues:
            issues.append("Не найден однозначный источник")
        report = (
            compare([h for h in hits if not h.get("history")], version)
            if not full
            else {}
        )
        if report.get("priority"):
            selected = [h for h in hits if h.get("match")]
            # Do not silently resolve homonyms of different versions or types.
            if len({(h["name"], h["version"]) for h in selected}) == 1 and all(
                h.get("type") for h in selected
            ):
                issues = [
                    err for err in issues if not err.startswith("Неоднозначная цель.")
                ]
        if report.get("conflicts"):
            issues.append(
                "Нет однозначного приоритета. Сверить основания и область действия."
            )
        key = (
            digest(rule_files),
            str(root),
            str(project.root),
            project.store or "-",
            source,
            change or "-",
            action,
            question,
            repr(paths),
            str(history),
            str(full),
            str(defer_evidence),
            str(include_evidence),
            version or "-",
            session,
            recipient,
        )
        answer = self.answers.render(
            key,
            hits,
            issues,
            previous=previous,
            budget=budget,
            limit=limit,
            cursor=cursor,
            full=full,
        )
        answer.update(notes=notes, source=source, authorized=False)
        if result.get("deferred_evidence"):
            answer["deferred_evidence"] = result["deferred_evidence"]
        if (
            report
            and not cursor
            and not answer.get("cursor")
            and not answer.get("page_limit")
            and (
                report["goal"]
                or report["observed"]
                or report["conflicts"]
                or report["priority"]
                or report["draft"]
                or report["implementation"]
                or report["superseded"]
                or version
            )
        ):
            answer["comparison"] = report
        return answer
