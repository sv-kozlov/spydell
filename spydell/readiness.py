"""Structural prerequisites only. An answer never grants execution rights."""

import hashlib
import re
from pathlib import Path

from . import constraints, links
from .graph import analyze
from .state import Snapshot
from .trace import inspect


def revision(directory: Path) -> str:
    """Bind the plan to file contents, not timestamps, unchecked progress or a Git ref."""
    digest = hashlib.sha256()
    tracked = {'tasks.md'}
    if directory.parent.name == 'changes' and directory.parent.parent.name == 'openspec':
        from .task_files import files as task_files
        tracked = {p.relative_to(directory).as_posix() for p in task_files(directory.parents[2], directory.name)}
    for path in sorted(directory.rglob("*")):
        name = path.relative_to(directory).as_posix()
        if not path.is_file() or name in {
            "acceptance/spec-review.md",
            "acceptance/qa-report.md",
            "acceptance/results.json",
            "acceptance.md",
        }:
            continue
        data = path.read_bytes()
        if name in tracked:
            from .state import _BOX
            from . import trace
            visible = {n for n, _ in trace._lines(path, preserve_indent=True)}
            lines = data.decode('utf-8').splitlines(keepends=True)
            for index, line in enumerate(lines):
                if index + 1 in visible and (box := _BOX.match(line)):
                    token = re.search(r'\[[^\]\r\n]*\]', line[:box.start(2)])
                    if token:
                        lines[index] = line[:token.start()] + '[ ]' + line[token.end():]
            data = ''.join(lines).encode('utf-8')
        digest.update(name.encode() + b"\0" + data + b"\0")
    return digest.hexdigest()


def read(path):
    if not path.is_file():
        return ""
    return re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)


def declared_gaps(directory):
    """One existing delta can satisfy the CLI glob even when others are absent."""
    proposal = read(directory / "proposal.md")
    names = set()
    for _, target, role in links.references(proposal):
        if role in {"spydell:nav", "spydell:evid"}:
            continue
        match = re.fullmatch(r"specs/([\w./-]+)/spec\.md(?:#[^)]*)?", target)
        if match:
            names.add(match[1])
    section = False
    for line in proposal.splitlines():
        if line.startswith("#"):
            section = bool(
                re.match(r"^### (?:New|Modified) Capabilities", line, re.IGNORECASE)
            )
        elif section and (item := re.match(r"^\s*[-*] `([\w./-]+)`", line)):
            names.add(item[1])
    return [
        f"specs/{name}/spec.md"
        for name in sorted(names)
        if ".." in name.split("/")
        or name.startswith("/")
        or not read(directory / "specs" / name / "spec.md").strip()
    ]


def missing_deltas(state):
    if state.schema != "spydell" or any(
        item["id"] == "specs" and item["status"] == "skipped"
        for item in state.status["artifacts"]
    ):
        return []
    return declared_gaps(state.directory)


def qa_issues(text):
    nonempty = [line.strip() for line in text.splitlines() if line.strip()]
    exception = re.compile(
        r"(?:user |пользовательск\w* )?QA (?:неприменим\w*|not applicable|does not apply)\s*[:.—-]\s*(\w.{5,})",
        re.IGNORECASE,
    )
    exceptions = [match for line in nonempty if (match := exception.fullmatch(line))]
    if exceptions:
        if len(nonempty) != 1:
            return ["acceptance/qa-plan.md — причина неприменимости QA должна быть единственной строкой плана"]
        if re.match(r"(?:todo|tbd)\b", exceptions[0][1].strip(), re.IGNORECASE):
            return ["acceptance/qa-plan.md — заполните причину неприменимости QA"]
        return []
    expected = [
        ("id",),
        ("роль", "role"),
        ("предусловие", "preconditions"),
        ("действия", "actions"),
        ("ожидаемый результат", "expected result"),
        ("наблюдение", "observed by"),
        ("сценарий", "scenario"),
        ("исполнитель", "executor"),
    ]
    header = None
    count = 0
    seen = set()
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        if not line.strip().startswith("|"):
            header = None
            continue
        raw_cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        cells = [c.lower() for c in raw_cells]
        if header is None:
            if all(any(name in cells for name in pair) for pair in expected):
                separator = lines[i].strip() if i < len(lines) else ""
                sep_cells = [c.strip() for c in re.split(r"(?<!\\)\|", separator.strip("|"))]
                if (len(set(cells)) != len(cells) or len(sep_cells) != len(cells)
                        or any(not re.fullmatch(r":?-{3,}:?", cell) for cell in sep_cells)):
                    return [f"acceptance/qa-plan.md:{i} — проверьте заголовки и разделитель таблицы"]
                header = [
                    next(cells.index(k) for k in pair if k in cells)
                    for pair in expected
                ]
                width = len(cells)
            continue
        if all(not cell.strip("-: ") for cell in cells):
            continue
        if len(cells) != width:
            return [f"acceptance/qa-plan.md:{i} — число ячеек не совпадает с заголовком"]
        if any(
            j >= len(cells) or (value := cells[j].strip("`").strip()) in {"", "—", "-", "?", "n/a"}
            or re.fullmatch(r"(?:todo|tbd)\b.*|<!--.*?-->|<[^<>]+>", value)
            for j in header
        ):
            return [f"acceptance/qa-plan.md:{i} — неполный критерий"]
        case = raw_cells[header[0]]
        if not re.fullmatch(r"Q(?:A-)?[0-9]+", case):
            return [f"acceptance/qa-plan.md:{i} — ID кейса должен иметь формат Q01 или QA-1"]
        if case in seen:
            return [f"acceptance/qa-plan.md:{i} — повторный ID проверки {case}"]
        seen.add(case)
        count += 1
    return (
        []
        if count
        else [
            "acceptance/qa-plan.md — нужны ID, роль, условия, действия, результат, наблюдение, сценарий и исполнитель либо причина неприменимости QA"
        ]
    )


def open_questions(directory):
    for filename in ("design.md", "proposal.md"):
        opened = False
        for line_no, line in enumerate(read(directory / filename).splitlines(), 1):
            if line.startswith("#"):
                opened = bool(
                    re.match(
                        r"^#+\s+(Open Questions|Открытые вопросы|Нерешённые вопросы)\b",
                        line,
                        re.IGNORECASE,
                    )
                )
            elif (
                opened
                and line.strip()
                and not re.search(
                    r"^\s*(?:[-*] )?(?:\[[xX]\]|(?:нет|none|n/a)[.!]?$)",
                    line,
                    re.IGNORECASE,
                )
            ):
                scope = re.match(r"^\s*(?:[-*] )?(?:\[ \] )?(\d+\.\d+)\b", line)
                yield (
                    scope[1] if scope else None,
                    f"{filename}:{line_no} — {line.strip()}",
                )


def _review_fields(review, label):
    # Keep empty values so an unfinished correction supersedes the earlier field.
    pattern = rf"(?im)^[ \t]*{re.escape(label)}[ \t]*:(.*)$"
    return [value.strip() for value in re.findall(pattern, review)]


def _review_issue(directory, review, version):
    # A revision belongs only to the decision that introduced its record.
    record = re.split(
        r"(?im)(?=^[ \t]*(?:Независимое ревью|Объём ревью)[ \t]*:)", review
    )[-1]
    verdicts = _review_fields(review, "Независимое ревью")
    approved = not verdicts or verdicts[-1].lower() in ("готово", "pass")
    if not approved or not (
        _review_fields(record, "Независимое ревью")
        or _single_spec_scope(directory, record)
    ):
        return "acceptance/spec-review.md — требуется независимое заключение"
    if _review_fields(record, "Проверенная редакция") != [version]:
        return "acceptance/spec-review.md — подтвердить редакцию плана"
    return None


def _single_spec_scope(directory, review):
    """Check a scoped assessment, never infer low risk from the file count."""
    scopes = _review_fields(review, "Объём ревью")
    reasons = _review_fields(review, "Обоснование")
    specs = list((directory / "specs").rglob("spec.md"))
    return (
        scopes == ["одиночная спека без риска, запроса и требований проекта"]
        and len(reasons) == 1
        and any(c.isalpha() for c in reasons[0])
        and reasons[0].lower() not in {"todo", "tbd", "n/a", "нет", "неизвестно"}
        and len(specs) == 1
        and specs[0].is_file()
        and specs[0].resolve() == directory.resolve() / specs[0].relative_to(directory)
    )


def assess(
    state: Snapshot,
    *,
    task=None,
    proposed=None,
    build=None,
    include_tree=False,
    epic=None,
    selection=None,
    consider_trial=False,
):
    cli = state.apply
    directory = state.directory
    issues = []
    tracking = cli["taskTrackingConfigured"]
    missing = cli.get("unavailableTrackingFiles")
    if missing:
        issues.append(f"Неполный список задач: {missing}")
    if cli["state"] == "blocked":
        issues.append(
            f"OpenSpec блокирует выполнение: {cli.get('missingArtifacts', [])}"
        )
    if not state.valid:
        issues.append("Не прошла строгая проверка OpenSpec")
    missing_specs = missing_deltas(state)
    issues.extend(f"Нет спецификации {f}" for f in missing_specs)
    tasks = cli.get("tasks", []) if tracking and not missing else []
    graph = (
        analyze(tasks, proposed, directory=directory)
        if tasks
        else {
            "mode": "unknown" if tracking else "not_applicable",
            "ready": [],
            "blocked": {},
            "dependencies": {},
            "done": [],
            "issues": [],
        }
    )
    if not tasks and (tracking or proposed or task):
        issues.append("Нет проверяемого списка задач")
    issues.extend(graph["issues"])
    if graph["issues"]:
        graph["ready"] = []
    version = revision(directory)
    review = read(directory / "acceptance/spec-review.md")
    from .focus import branch, hierarchy

    tree = None
    invalid_tree = False
    if tasks and not graph["issues"]:
        try:
            if selection:
                epic = selection["owners"].get(task, selection["primary"])
            tree = hierarchy(directory, tasks, graph, version, build, epic)
        except ValueError as error:
            invalid_tree = True
            issues.append(str(error))
    review_issue = None
    if state.schema == "spydell":
        issues.extend(qa_issues(read(directory / "acceptance/qa-plan.md")))
        if not any(
            x["id"] == "specs" and x["status"] == "skipped"
            for x in state.status["artifacts"]
        ):
            issues.extend(inspect(directory))
        review_issue = _review_issue(directory, review, version)
        if review_issue:
            issues.append(review_issue)
    locations = {}
    for row in tasks:
        num = row["description"].split()[0] if row["description"].split() else ""
        locations[num] = (
            f"{Path(row['sourcePath']).relative_to(directory)}:{row['line']}"
        )
    blockers = {}
    hold = constraints.hold(directory) or (selection or {}).get("hold")
    if hold:
        issues.insert(0, hold)
    links, conditions = constraints.requirements(directory, tasks)
    for num, values in conditions.items():
        blockers[num] = ["Требуется подтверждение " + value for value in values]
    archives = [] if include_tree else constraints.archives(directory)
    if not include_tree:
        issues.extend(f"Требуется архив {name}" for name in archives)
        for num, values in links.items():
            if not selection:
                blockers.setdefault(num, []).append(
                    "Сверить в очереди проекта " + ", ".join(values)
                )
            elif num in selection["waiting"]:
                blockers.setdefault(num, []).append(selection["waiting"][num])
    general_question = False
    for num, question in open_questions(directory):
        if num in locations:
            blockers.setdefault(num, []).append(question)
        else:
            general_question = True
            issues.append(question)
    if task and task not in locations:
        issues.append(f"Неизвестная задача {task}")
    if graph.get("unconfirmed"):
        # Keep a plain checklist serial without turning order into graph edges.
        # In a mixed list a named prerequisite can start, but moving an unmarked
        # acceptance item to the top must not promote it to a starting point.
        deps = graph["dependencies"]
        required = {p for parents in deps.values() for p in parents}
        unconfirmed = graph["unconfirmed"]
        plain = len(unconfirmed) == len(deps) - len(graph["done"])
        for n in unconfirmed:
            if n not in required and not (plain and n == unconfirmed[0]):
                blockers.setdefault(n, []).append(
                    "Ведущему уточнить связи старого списка"
                )
    # A checkbox alone is insufficient evidence of an independently reviewed prerequisite.
    for num in graph["ready"]:
        for dep in graph["dependencies"].get(num, []):
            if not re.search(
                rf"(?m)^Проверено {re.escape(dep)}: {version} .+\S$", review
            ):
                blockers.setdefault(num, []).append(
                    f"{dep} — сверить свидетельство и актуальность общей основы"
                )
    if not graph["issues"] or (consider_trial and graph.get("numbered_valid")):
        from graphlib import TopologicalSorter

        for num in TopologicalSorter(graph["dependencies"]).static_order():
            for parent in graph["dependencies"][num]:
                for reason in blockers.get(parent, []):
                    if reason not in blockers.setdefault(num, []):
                        blockers[num].append(reason)
    ready = [num for num in graph["ready"] if not task or num == task]
    candidates = [n for n in ready if n not in blockers]
    focus = {}
    if tree:
        depth = tree["depth"]
        focus = {
            "focus": branch(tree, task),
            "deferred": [n for n in candidates if n not in depth],
        }
        candidates = sorted(
            (n for n in candidates if n in depth), key=depth.get, reverse=True
        )
        if include_tree:
            focus["tree"] = {k: tree[k] for k in ("nodes", "paths")}
            focus["links"] = links
        if (
            task
            and task not in depth
            and task not in graph["done"]
            and task not in (selection or {}).get("batch", [])
        ):
            blockers.setdefault(task, []).append(
                f"Вне цели главного эпика {tree['main']}"
            )
    if selection:
        focus["project"] = selection
        allowed = selection["batch"]
        for n in ready:
            if n not in allowed:
                blockers.setdefault(n, []).append(
                    selection["waiting"].get(n, selection["reason"])
                )
        candidates = [n for n in allowed if n in ready and n not in blockers]
        focus["deferred"] = [n for n in ready if n not in candidates]
    relevant = {task} if task else set(locations)
    if task:
        relevant.update(graph["dependencies"].get(task, []))
    # This is a question for the lead about a disposable reproduction, never
    # an execution candidate. Keep every package issue and every real edge.
    if (
        consider_trial and task and not proposed and not selection
        and cli["state"] == "ready" and not cli.get("missingArtifacts")
        and not (hold or archives or general_question or missing_specs or invalid_tree)
        and graph.get("numbered_valid") and task in graph["dependencies"]
        and task not in graph["done"] and task not in graph["unconfirmed"]
        and task not in blockers and (issues or task in graph["blocked"])
    ):
        focus["trial"] = {"task": task, "waiting_for": graph["blocked"].get(task, [])}
    return {
        "change": directory.name,
        "missing_specs": missing_specs,
        **({"review_issue": review_issue} if review_issue else {}),
        "schema": state.schema,
        "cli": cli["state"],
        "progress": cli.get("progress"),
        "mode": graph["mode"],
        "ready": ready,
        "blocked": {k: v for k, v in graph["blocked"].items() if k in relevant},
        "issues": issues,
        "blockers": {k: v for k, v in blockers.items() if k in relevant},
        "sources": {k: v for k, v in locations.items() if k in relevant},
        "revision": version,
        **focus,
        "candidates": [] if issues else candidates,
        "authorized": False,
        "next": (
            "authorized=false означает, что CLI не выдаёт полномочий. "
            "Явное поручение текущей сессии действует в своих границах. "
            "Сверить ограничения, решения, независимость и актуальность свидетельств."
        ),
    }
