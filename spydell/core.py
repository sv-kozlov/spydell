"""One allowlist and one read-only dispatcher for both transports."""

import re
from pathlib import Path
from threading import Lock

from .actions import GUIDES, check, guide, next_step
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
        "if": {"properties": {"operation": {"const": "next"}}},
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
                    *VIEWS,
                ],
            },
            "brief": {
                **TEXT,
                "description": "Цель для краткой сверки проекта до утверждения очереди",
            },
            "goal": {**TEXT, "description": "Текущая цель поручения для context или handoff"},
            "criterion": {**TEXT, "description": "Как проверить результат поручения"},
            "constraints": {**TEXT, "description": "Ограничения текущего поручения"},
            "change": TEXT,
            "action": {"type": "string", "enum": list(GUIDES)},
            "paths": {"type": "array", "items": TEXT},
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
        typ = {"boolean": bool, "integer": int, "string": str, "array": list}[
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
        if op != "next" and "change" not in args:
            raise ValueError("Укажите пакет через --change")
        if op in ("context", "handoff") and "task" not in args:
            raise ValueError("Укажите задачу")
        if op in VIEWS and "proposed" in args:
            raise ValueError("Представление не принимает предполагаемую отметку")
        if {"case", "section"} & args.keys() and op != "report":
            raise ValueError("Отбор результатов доступен только для report")
        if {"session", "recipient", "previous"} & args.keys() and op not in (
            "context",
            "handoff",
        ):
            raise ValueError("Повтор доступен для context и handoff")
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
        if (op == "action") != ("action" in args):
            raise ValueError("Укажите действие только для operation=action")
        if (op == "incoming") != ("paths" in args) or args.get("paths") == []:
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
            if (name == "execute" or args.get("source") == "guide") and (
                issue := runtime_issue()
                or (args.get("action") and skill_issue(args["action"]))
            ):
                return {"issues": [issue], "authorized": False, "complete": False}
            if name == "ask":
                return self.ask(**args)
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
                task=task,
                build=build,
                selection=selection,
                **options,
            )
        if operation == "action":
            return check(state, action, task, proposed, build, selection)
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
