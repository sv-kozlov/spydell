"""Dispatch the shared API and bind each assignment to its project snapshot."""

import re
from threading import Lock
from contextlib import nullcontext

from .actions import check, guide, next_step
from .api import SCHEMAS as SCHEMAS, VIEWS, question_plan, validate
from .compat import runtime_issue, skill_issue
from .context import Answers, compare, digest
from .contracts import Contracts
from .index import Index
from .acceptance import analysis_for
from .readiness import assess
from .state import Project
from .trace import evidence
from .workspace import guard as guard_workspace


def _compatibility_issue(action):
    return runtime_issue() or (action and skill_issue(action))


class Reader:
    def __init__(self, project: Project):
        self.project = project
        self.answers = Answers()
        self.indexes = {}
        self.dashboard = None
        self.checkout = None
        from uuid import uuid4
        self.page_scope = uuid4().hex
        self.lock = Lock()

    def call(self, name, args, *, channel='mcp', effect_guard=None, status_only=False):
        validate(name, args)
        if name == "test_run":
            from .testing.runner import run
            guard_workspace(self.project.planning)
            return run(self.project, args, channel)
        with self.lock, effect_guard if effect_guard is not None else nullcontext():
            if name not in ("transaction_recover", "ids_compare", "init", "matrices_compare", "design_audit", "journey_check"):
                preview = name in ("matrices_check", "resources_preview") or (name == "config_check" and args.get("bundle", False))
                current = guard_workspace(self.project.planning, preview=preview)
                if current != self.checkout:
                    self.answers = Answers()
                    self.indexes.clear()
                    self.checkout = current
            if name in ("test_query","test_record"):
                from .testing import handle
                if status_only and "request_id" not in args:
                    from .testing.reporting import report
                    return report(self.project, args, status_only=True)
                return handle(self.project, name, args, channel)
            if (name != "ask" or args.get("source") == "guide") and (
                issue := _compatibility_issue(args.get("action"))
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

                return openspec_config(self.project, **args)
            if name in ("matrices_check", "matrices_compare"):
                from .matrix_batch import run
                return run(self.project, args)
            if name == "journey_check":
                from .journey import check as check_journey
                return check_journey(args)
            if name == "design_audit":
                from .design_audit import run
                return run(args)
            if name in ("resources_preview", "resources_apply"):
                from .resource_batch import run
                return run(self.project, args, apply=name == "resources_apply")
            if name == "task_complete":
                from .completion import complete
                if issue := skill_issue("implement"):
                    raise ValueError(issue)
                return complete(self, args)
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

    def summary(self, change, build):
        """One locked snapshot, shared with the existing verify decision."""
        from .acceptance import summarize
        from .state import StateError
        with self.lock:
            guard_workspace(self.project.planning)
            if issue := _compatibility_issue("verify"):
                return (dict(change=change, build=build, authorized=False,
                             complete=False, evidence_complete=False, issues=[issue]), [], None)
            for attempt in range(2):
                try:
                    state = self.project.read(change)
                    rows = {}
                    result = self._action(state, change, "verify", None, None, build, None, {},
                                          analysis=analysis_for(state, self.project), observations=rows)
                    state.check_current()
                    return (*summarize(result, rows, build), digest(sorted((str(k),v) for k,v in state.files.items())))
                except StateError as error:
                    if not attempt:
                        continue
                    return (dict(change=change, build=build, authorized=False,
                                 evidence_complete=False, issues=[str(error)]), [], None)

    def _action(self, state, change, action, task, proposed, build, selection, options, *, analysis, observations=None):
        result = check(state, action, task, proposed, build, selection, analysis=analysis, observations=observations)
        if action in ("implement", "verify", "finish"):
            from .project_guidance import collect

            source = "archive" if action == "finish" else "apply"
            payload = self.project._json("instructions", "archive", "--change", change) if source == "archive" else state.apply
            if source == "archive" and payload.get("changeName") != change:
                raise ValueError("OpenSpec вернул инструкции архивирования другого пакета")
            hits, issues = collect(payload, source) if source == "archive" else analysis.guidance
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

    def prepare_write(self, options):
        """One short-lived snapshot for both mandatory checks of a managed write."""
        from .artifacts import derive
        from .priorities import configured

        validate("execute", options)
        if options.get("action") != "implement" or options["operation"] != "handoff":
            raise ValueError("Для записи требуется поручение implement")
        change, task = options["change"], options["task"]
        build = options.get("build")
        with self.lock:
            checkout = guard_workspace(self.project.planning, writing=True)
            issue = _compatibility_issue("implement")
            if issue:
                raise ValueError(issue)
            priorities = self.project.planning / "openspec/priorities.md"
            original = priorities.read_bytes() if configured(self.project) else None
            selection, analyses = self._selection(change, build)
            if change not in analyses:
                analyses[change] = analysis_for(self.project.read(change), self.project)
            analysis = analyses[change]
            state = analysis.state

            snapshots = tuple(item.state for item in analyses.values())

            def guard():
                if guard_workspace(self.project.planning, writing=True) != checkout:
                    raise ValueError("Рабочая копия изменилась во время проверки")
                for snapshot in snapshots:
                    snapshot.check_current()
                current = priorities.read_bytes() if configured(self.project) else None
                if current != original:
                    raise ValueError("Приоритеты изменились во время проверки")

            gate = self._action(state, change, "implement", task, None, build, selection, {}, analysis=analysis)
            if not gate.get("strict_valid") or task not in gate.get("candidates", []):
                raise ValueError("Нет допуска к реализации задачи")
            args = {k: v for k, v in options.items() if k != "change"}
            view = derive(self.project, state, selection=selection, analysis=analysis, gate=gate, **args)
            guard()
            return view, guard

    def _selection(self, change, build):
        from .priorities import configured, for_change, schedule

        if not configured(self.project):
            return None, {}
        queue, analyses = schedule(self.project.catalog(), build)
        return for_change(queue, change), analyses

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
        if operation == "glossary":
            from .glossary import audit
            from .task_files import files

            root = self.project.planning
            if not change:
                return audit(root, domain=options.get("domain"), paths=paths)
            state = self.project.read(change)
            sources = sorted((state.directory / "specs").rglob("*.md")) + files(root, change)
            result = audit(root, state.directory, paths=[str(p.relative_to(root)) for p in sources])
            state.check_current()
            return result
        if operation == "resource_edit":
            from .resource_editor import edit

            return edit(self.project, change, options["resource"])
        if operation == "resource":
            from .resource_writer import write

            return write(self.project, change, options["resource"])
        if operation == "question_plan":
            return question_plan.plan(options["plan"])
        if operation == "questions":
            from .question_resources import record, record_batch

            if "questions" in options:
                return record_batch(self.project, paths[0], options["questions"])
            return record(self.project, paths[0], options["question"], options.get("references", []))
        if operation == "incoming":
            from .verification import incoming

            return incoming(self.project, change, paths)
        selection = None
        analyses = {}
        if operation in (
            "next",
            "context",
            "handoff",
            "readiness",
            "dependencies",
        ) or action in ("implement", "finish"):
            if not change:
                from .priorities import schedule

                sources = {} if "brief" in options else None
                catalog = self.project.catalog()
                queue, _ = schedule(catalog, build, sources=sources)
                if "brief" in options:
                    from .brief import summarize

                    return summarize(
                        catalog, queue, options["brief"], build, sources,
                        criterion=options.get("criterion"),
                        constraints=options.get("constraints"),
                    )
                return queue
            selection, analyses = self._selection(change, build)
        analysis = analyses.get(change) or analysis_for(self.project.read(change), self.project)
        state = analysis.state
        if operation == "next":
            from .discovery import project_goal

            declared = project_goal(self.project.planning, change)
            if declared["status"] == "conflict":
                raise ValueError(f"Расходятся цели проекта: {declared['candidates']}")
            result = next_step(state, build, selection, analysis=analysis)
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
                analysis=analysis,
                gate=None,
                **options,
            )
        if operation == "action":
            from .agents import policy

            result = self._action(state, change, action, task, proposed, build, selection, options, analysis=analysis)
            if options.get("include_matrix"):
                from .artifacts import derive

                matrix = derive(self.project, state, "matrix", analysis=analysis)
                result["matrix_info"] = dict(
                    row_count=len(matrix["rows"]), issue_count=len(matrix["issues"]),
                    complete=matrix["complete"], issues=matrix["issues"],
                    unlinked_qa_cases=matrix["unlinked_qa_cases"],
                    unmapped_columns=matrix.get("unmapped_columns", []),
                )
                state.check_current()
            return dict(result, delegation=policy(self.project.root))
        if operation == "coverage":
            from .trace import EVIDENCE_SCOPE

            version = analysis.version
            issues = list(analysis.index.coverage[1])
            issues.extend(f"Нет спецификации {f}" for f in analysis.missing)
            details = {}
            proof = evidence(state.directory, version, build, index=analysis.index, details=details)
            state.check_current()
            structure = state.valid and not issues
            return {
                "change": change,
                "cli": state.apply["state"],
                "revision": version,
                **details,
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
            analysis=analysis,
            build=build,
            selection=selection,
        )
        # A normal check has no confirmed delivery address. Name the needed
        # outcome once, independently of the complete list of blockers.
        target = task or proposed
        waiting = result.get("blocked", {}).get(target)
        if waiting and not result.get("issues"):
            result["next"] = (
                f"Для задачи {target} сначала подтвердите выполнение {waiting[0]}. "
                "CLI не выдаёт полномочий. Поручение текущей сессии действует в своих границах."
            )
        state.check_current()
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
        lookup=False,
    ):
        project = self.project
        if source == "guide":
            hits, issues = guide(action, question)
            key = (
                str(project.root),
                str(project.planning),
                project.store or "-",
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
            question, change=change, history=history, paths=paths, full=full, lookup=lookup,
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
            repr((paths, lookup)),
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
