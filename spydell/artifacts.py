"""Derived views. OpenSpec and the original evidence remain authoritative."""

from collections import Counter

from . import trace
from .acceptance import analysis_for, reader_for


def matrix(directory, task_ids, *, index=None):
    """Retain unresolved scenarios as draft rows, never invent a test or a mapping."""
    index = index or trace.Trace(directory)
    links, structural = index.coverage
    issues = list(structural)
    rows = []
    for item in sorted(links, key=lambda x: (x.path, x.line)):
        for location, data in links[item] or [(None, {})]:
            test = trace.test_name(data)
            checks, notes = index.checks(test) if test else ({}, [])
            raw = data.get("tasks", "").strip()
            numbers = [n.strip() for n in raw.split(",")] if raw else []
            source = "acceptance/" + location if location else item.location
            if task_ids and location and "tasks" not in data:
                issues.append(f"{source} — не распознан столбец Tasks в матрице")
            if task_ids and not numbers:
                issues.append(f"{source} — нет связи с задачей")
            if len(set(numbers)) != len(numbers) or any(
                n not in task_ids for n in numbers
            ):
                issues.append(f"{source} — проверить номера задач «{raw}»")
            rows.append(
                {
                    **({"profile": data["profile"]} if "profile" in data else {}),
                    "path": item.path,
                    "requirement": item.requirement,
                    "scenario": item.title,
                    "spec": item.location,
                    "source": source,
                    "tasks": numbers,
                    "test": test,
                    "checks": list(checks),
                    "qa_cases": [case for case in checks if index.qa_targets.get(case) == item],
                    "unresolved": list(notes),
                    "implementation": data.get("implementation", ""),
                }
            )
    return rows, issues


def _matrix_links(snapshot):
    """Keep row multiplicity and task/check groupings. Ignore presentation and line numbers."""
    if (not isinstance(snapshot, dict) or snapshot.get("operation") != "matrix"
            or snapshot.get("scope") != "change" or not isinstance(snapshot.get("rows"), list)
            or not isinstance(snapshot.get("issues"), list)
            or not isinstance(snapshot.get("unlinked_qa_cases"), list)
            or not all(isinstance(case, str) for case in snapshot["unlinked_qa_cases"])
            or not all(isinstance(snapshot.get(k), str) and snapshot[k].strip()
                       for k in ("revision", "change", "planning"))):
        raise ValueError("Нужен полный JSON из check matrix без --task")
    links = Counter()
    for row in snapshot["rows"]:
        if (not isinstance(row, dict)
                or not all(isinstance(row.get(k), str) for k in ("path", "requirement", "scenario"))
                or not all(isinstance(row.get(k), list) and all(isinstance(v, str) for v in row[k])
                           for k in ("checks", "tasks", "unresolved", "qa_cases"))):
            raise ValueError("Некорректная строка матрицы")
        links[(row["path"], row["requirement"], row["scenario"],
               tuple(sorted(row["checks"])), tuple(sorted(row["tasks"])), tuple(sorted(row["qa_cases"])))] += 1
    return links


def compare_matrix(before, after):
    """Compare coverage links only. No test result or acceptance carries over."""
    old, new = _matrix_links(before), _matrix_links(after)
    if before["change"] != after["change"]:
        raise ValueError("Матрицы относятся к разным пакетам")
    if before["planning"] != after["planning"]:
        raise ValueError("Матрицы относятся к разным корням планирования")

    def differences(delta):
        return [dict(path=path, requirement=requirement, scenario=scenario, checks=list(checks),
                     tasks=list(tasks), qa_cases=list(qa_cases))
                for path, requirement, scenario, checks, tasks, qa_cases in sorted(delta.elements())]

    def gaps(snapshot):
        issues = list(snapshot["issues"])
        issues.extend(f"qa-plan.md — нет связи {case} с матрицей" for case in snapshot["unlinked_qa_cases"])
        if snapshot.get("complete") is not True and not issues:
            issues.append("Не подтверждена полнота матрицы")
        for row in snapshot["rows"]:
            if row["unresolved"] or not row["checks"] or not row["tasks"]:
                issues.append(f"{row['path']} — неполная связь для «{row['scenario']}»")
        return issues

    previous, current = gaps(before), gaps(after)
    return dict(change=after["change"], before_revision=before["revision"], revision=after["revision"],
                removed=differences(old - new), added=differences(new - old),
                before_issues=previous, issues=current, authorized=False,
                unchanged=bool(old) and old == new and not previous and not current)


def report(directory, revision, rows, selected, build=None, case=None, section=None, *, index=None):
    """Report only selected checks, while grading every required check."""
    index = index or trace.Trace(directory, publication=reader_for(directory))
    required = {}
    notes = []
    ambiguous = set()
    gaps = []
    for row in rows:
        ids, extra = index.checks(row["test"]) if row["test"] else ({}, [])
        required.update(ids)
        if extra:
            gaps.append(
                {
                    "source": row["source"],
                    "test": row["test"],
                    "qa": [k for k, v in ids.items() if v == trace.QA],
                }
            )
            path, _, line = row["source"].rpartition(":")
            if path == "acceptance/spec-matrix.md" and line.isdecimal():
                ambiguous.add(int(line))
        notes.extend(
            f"{row['source']} — уточнить смешанную проверку {label}" for label in extra
        )
    details = {}
    sources, records, issues = trace.results(directory, revision, required, build, index=index, details=details)
    issues.extend(notes)
    wanted = {k: required[k] for row in selected for k in row["checks"]}
    if case is not None:
        if case not in wanted:
            issues.append(f"Нет связи с проверкой {case} в выборке")
        wanted = {k: v for k, v in wanted.items() if k == case}
    if section:
        name = trace.QA if section == "qa" else trace.TECHNICAL
        wanted = {k: v for k, v in wanted.items() if v == name}
    if not wanted:
        issues.append("Нет проверок в выборке")
    current = bool(
        build
        and not details.get("publication_outdated")
        and details.get("reason") != "plan_mismatch"
        and (trace.RESULTS in sources or set(required.values()) <= set(sources))
        and sources
        and all(
            s["revision"] == revision and s["build"] == build for s in sources.values()
        )
    )
    return {
        **details,
        "expected_build": build,
        "ambiguous_matrix_lines": sorted(ambiguous),
        "unresolved_links": gaps,
        "build_mismatch": bool(
            build and any(s["build"] and s["build"] != build for s in sources.values())
        ),
        "sources": sources,
        "current": current,
        "evidence_complete": current and not issues,
        "evidence_scope": trace.EVIDENCE_SCOPE,
        "evidence_issues": issues,
        "results": {
            k: records.get(k, {"status": "missing", "reported_status": "", "proof": "", "source": source})
            for k, source in wanted.items()
        },
    }


def _cell(value):
    return str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def _table(headers, rows):
    yield "| " + " | ".join(headers) + " |"
    yield "|" + "---|" * len(headers)
    for row in rows:
        yield "| " + " | ".join(map(_cell, row)) + " |"


def markdown(view):
    """Render to stdout. Never promote old observations to the requested revision."""
    kind = view["operation"]
    if kind == "next":
        draft = view.get("draft") or view.get("task_draft")
        if not draft:
            raise ValueError("Нет черновика для переноса. Сверьте next без --markdown")
        return draft["markdown"].rstrip("\n")
    lines = [f"# {kind} · {view['change']}", ""]
    lines += ["- " + _cell(s) for s in view["issues"] + view.get("evidence_issues", [])]
    if kind == "matrix":
        with_profile = any("profile" in r for r in view["rows"])
        lines += [
            "",
            *_table(
                [
                    "Capability",
                    "Requirement",
                    "Scenario",
                    "Implementation",
                    "Test",
                    "Tasks",
                    *(["Profile"] if with_profile else []),
                ],
                (
                    (
                        r["path"],
                        r["requirement"],
                        r["scenario"],
                        r["implementation"],
                        r["test"] or "TODO",
                        ", ".join(r["tasks"]),
                        *([r.get("profile", "")] if with_profile else []),
                    )
                    for r in view["rows"]
                ),
            ),
        ]
    elif kind == "report":
        lines.append(view.get("evidence_scope", trace.EVIDENCE_SCOPE))
        if view.get("source") == "published":
            counts, scenarios = view["counts"], view["scenarios"]
            lines.extend([
                "",
                f"Опубликованная приёмка по всему плану. Пройдено {counts['passed']} из {sum(counts.values())}. "
                f"Провалено {counts['failed']}, заблокировано {counts['blocked']}, без результата {counts['missing']}.",
                f"Подтверждено сценариев {scenarios['passed']} из {scenarios['total']}.",
            ])
        labels = {(s["revision"], s["build"]) for s in view["sources"].values()}
        if len(labels) == 1:
            revision, build = labels.pop()
            lines.extend(
                ["", f"Plan revision: {_cell(revision)}", f"Build: {_cell(build)}"]
            )
        if not view["current"]:
            lines.append("Актуальность для запрошенной сборки не подтверждена.")
        lines.extend(
            [
                "",
                *_table(
                    ["ID", "Status", "Evidence", "Source"],
                    (
                        (key, r["status"], r["proof"], r["source"])
                        for key, r in view["results"].items()
                    ),
                ),
            ]
        )
    else:
        raise ValueError("Markdown доступен для matrix и report")
    return "\n".join(lines)


def _rules(project, issues):
    """Fingerprint host-selected instructions without following links from the package."""
    from .context import digest
    from .index import RULES

    rules = {}
    roots = {"project": project.root}
    if project.root != project.planning:
        roots["planning"] = project.planning
    for area, root in roots.items():
        for name in sorted(RULES):
            path = root / name
            if path.resolve() != path:
                issues.append(f"{area}/{name} — неоднозначный источник правил")
            elif path.exists():
                if not path.is_file() or path.stat().st_nlink != 1:
                    issues.append(f"{area}/{name} — недоступные правила")
                else:
                    rules[f"{area}/{name}"] = digest(path.read_text(encoding="utf-8"))
    return rules


def _body(lines, headings, offset):
    end = next((n - 1 for n in headings if n > offset), len(lines))
    return "\n".join(lines[offset:end]).strip()


def _details(index, rows):
    """Send each shared requirement and implementation reference once."""
    files, requirements, places = {}, {}, {}
    for row in rows:
        path = row["path"]
        if path not in files:
            files[path] = (index.directory / path).read_text(encoding="utf-8").splitlines()
        lines, headings = files[path], index.headings[path]
        start = int(row["spec"].rsplit(":", 1)[1])
        heading = max(
            n
            for n, v in headings.items()
            if n < start and v.startswith("### Requirement:")
        )
        ref = f"{path}:{heading}"
        if ref not in requirements:
            requirements[ref] = {
                "title": row["requirement"],
                "rule": _body(lines, headings, heading),
            }
        row["requirement"] = ref
        row["criteria"] = _body(lines, headings, start)
        del row["path"]
        if row["implementation"]:
            key = places.setdefault(row["implementation"], len(places) + 1)
            row["implementation"] = key
        for key in ("test", "tasks", "source", "implementation", "unresolved"):
            if (
                not row[key]
                or key in ("tasks", "source")
                or (key == "test" and not row.get("unresolved"))
            ):
                row.pop(key, None)
    return requirements, {str(i): p for p, i in places.items()}


def _task_view(
    project,
    analysis,
    gate,
    task,
    view,
    selected,
    build,
    session,
    recipient,
    previous,
    selection,
    action,
    profiles,
    include_instructions,
):
    from .context import digest

    state = analysis.state
    directory = state.directory
    issues = view["issues"]
    if selection:
        view["project"] = selection
    issues.extend(i for i in gate["issues"] if i not in issues)
    if state.apply.get("lifecycleError"):
        issues.append("OpenSpec: некорректная конфигурация lifecycle; исправьте и повторите допуск")
    rules = _rules(project, issues)
    tasks = {
        r["description"].split()[0]: r
        for r in state.apply.get("tasks", [])
        if r["description"].split()
    }

    from .scope_context import collect

    scope = collect(project.planning, directory, task, tasks.get(task, {}).get("sourcePath"))
    issues.extend(scope.pop("issues"))
    view["scope_context"] = scope
    hits, guidance_issues = analysis.guidance
    guidance = [dict(hit) for hit in hits]
    issues.extend(guidance_issues)
    scoped = {item["text"]: index for index, item in enumerate(scope["items"]) if "text" in item}
    for item in guidance:
        if item["text"] in scoped:
            item["scope_ref"] = scoped[item.pop("text")]
    view["project_guidance"] = {"items": guidance, "source": "openspec instructions apply"}

    def summary(number):
        return {
            "id": number,
            "done": tasks[number]["done"],
            "text": tasks[number]["description"],
            "source": gate["sources"].get(number),
        }

    if "focus" in gate:
        view["focus"] = gate["focus"]
    parents = analysis.graph["dependencies"].get(task, [])
    view.update(
        task=summary(task) if task in tasks else None,
        dependencies=[summary(n) for n in parents if n in tasks],
        ready=gate["ready"],
        blocked=gate["blocked"],
        blockers=gate["blockers"],
        candidates=[] if issues else gate["candidates"],
        rules=list(rules),
        mode="full",
        references=[r["source"] for r in selected],
        checks=list(dict.fromkeys(k for r in selected for k in r["checks"])),
    )
    from .glossary import for_task

    details = [dict(row) for row in selected]
    requirements, places = _details(analysis.index, details)
    vocabulary = for_task(project.planning, directory, view, requirements, details)
    if any(vocabulary.values()):
        view["glossary"] = {key: value for key, value in vocabulary.items() if value}
    if action and task in tasks:
        from .assignments import prepare
        from .agents import policy

        view["delegation"] = policy(project.root)

        try:
            view["assignment"] = prepare(
                action, profiles, tasks[task]["description"], selected, include_instructions,
                glossary=vocabulary,
            )
        except (OSError, ValueError) as error:
            issues.append(f"Поручение {task}: {error}")
            view["candidates"] = []
    if issues or task in gate["blockers"] or task in gate["blocked"]:
        view["next"] = "Устранить препятствия и повторить проверку до правок."
        cycle = "inspect"
    elif tasks[task]["done"]:
        view["next"] = "Задача отмечена. Сверить результаты и сборку."
        cycle = "verify"
    elif task not in gate["candidates"]:
        view["next"] = "Сверить доступность задачи и основания перед работой."
        cycle = "inspect"
    else:
        view["next"] = (
            "Сверить поручение, сценарии, контракт и актуальность свидетельств."
        )
        cycle = "act"
    view["cycle"] = {"step": cycle, "advisory": True}
    # revision normalizes checkboxes and omits review and results. Bind them separately.
    binding = [
        str(project.root),
        str(project.planning),
        project.store,
        session,
        recipient,
        build,
        view,
        rules,
        state.apply.get("progress"),
        [(n, t["done"]) for n, t in tasks.items()],
    ]
    for name in ("acceptance/spec-review.md", trace.RESULTS, trace.QA, trace.TECHNICAL):
        p = directory / name
        binding.append(digest(p.read_text(encoding="utf-8")) if p.exists() else None)
    view["version"] = digest(binding)
    if (
        previous
        and session
        and recipient
        and previous == view["version"]
        and not issues
    ):
        view["mode"] = "unchanged"
        if "glossary" in view:
            view["glossary"].pop("terms", None)
            if not view["glossary"]:
                del view["glossary"]
        if "assignment" in view:
            for key in ("instructions", "sources", "criteria", "evidence_rule", "focus_rule"):
                view["assignment"].pop(key, None)
            view["assignment"]["delivery"] = "unchanged"
            view["assignment"]["loading_rule"] = (
                "Используй прежние инструкции и цели. Если после сжатия не хватает данных, "
                "запроси restore_context=true или повтори без previous."
            )
        items = view["scope_context"]["items"]
        keep = {item.get("text_ref", index) for index, item in enumerate(items)
                if item["field"] == "constraints"}
        for index, item in enumerate(items):
            if item["field"] != "constraints" and item.get("text_ref", index) not in keep:
                item.pop("text", None)
                item["unchanged"] = True
        for item in view["project_guidance"]["items"]:
            item.pop("text", None)
            item["unchanged"] = True
    elif view["operation"] == "context" or "assignment" in view:
        view["requirements"], view["places"] = requirements, places
        view["rows"] = details


def derive(
    project,
    state,
    operation,
    *,
    task=None,
    case=None,
    section=None,
    build=None,
    session=None,
    recipient=None,
    previous=None,
    selection=None,
    goal=None,
    criterion=None,
    constraints=None,
    action=None,
    profiles=None,
    include_instructions=False,
    restore_context=False,
    analysis=None,
    gate=None,
):
    from .readiness import assess
    from .state import stamp

    directory = state.directory
    before = stamp(directory) if state.files is None else None
    analysis = analysis or analysis_for(state, project)
    graph = analysis.graph
    rows, issues = matrix(directory, graph["dependencies"], index=analysis.index)
    issues.extend(graph["issues"])
    if not state.valid:
        issues.append("Не прошла строгая проверка OpenSpec")
    if state.apply.get("unavailableTrackingFiles"):
        issues.append("Неполный список задач")
    issues.extend(f"Нет спецификации {f}" for f in analysis.missing)
    selected = rows if task is None else [r for r in rows if task in r["tasks"]]
    if task and task not in graph["dependencies"]:
        issues.append(f"Неизвестная задача {task}")
    elif task and not selected:
        issues.append(f"Нет связи с задачей {task} в acceptance/spec-matrix.md")
    version = analysis.version
    view = {
        "operation": operation,
        "change": directory.name,
        "revision": version,
        "schema": state.schema,
        "cli": state.apply["state"],
        "issues": issues,
        "authorized": False,
    }
    if operation == "matrix":
        view["planning"] = str(project.planning)
        view["scope"] = "change" if task is None else "task"
        if task is None:
            linked = {case for row in rows for case in row["qa_cases"]}
            view["unlinked_qa_cases"] = sorted(analysis.index.qa_targets.keys() - linked)
        view["rows"] = selected
    else:
        proof = report(directory, version, rows, selected, build, case, section, index=analysis.index)
        if operation == "report":
            view.update(proof)
            if not proof["results"]:
                issues.append("Не найдены запрошенные проверки")
        else:
            from .discovery import project_goal

            declared = project_goal(project.planning, directory.name)
            if operation == "handoff" and not goal:
                issues.append("Не задана цель поручения. Передайте её через --goal.")
            if declared["status"] == "conflict":
                issues.append("Расходятся цели проекта. Сверьте project_goal.candidates.")
            view.update(
                project_goal=declared,
                user_goal=goal,
                criterion=criterion,
                constraints=constraints,
                expected_build=build,
                current=proof["current"],
                evidence_complete=proof["evidence_complete"],
                evidence_scope=proof["evidence_scope"],
                evidence_issue_count=len(proof["evidence_issues"]),
                evidence_sources=list(proof["sources"]),
            )
            if proof["current"]:
                view["observations"] = {
                    k: {"status": v["status"], "source": v["source"]}
                    for k, v in proof["results"].items()
                }
            if gate is None:
                gate = assess(state, task=task, build=build, selection=selection, analysis=analysis)
            _task_view(
                project,
                analysis,
                gate,
                task,
                view,
                selected,
                build,
                session,
                recipient,
                None if restore_context else previous,
                selection,
                action,
                profiles,
                include_instructions,
            )
            if view["mode"] == "unchanged" and "assignment" not in view:
                view.pop("observations", None)
        if issues:
            view["evidence_complete"] = False
    view["complete"] = not issues
    state.check_current(before)
    return view
