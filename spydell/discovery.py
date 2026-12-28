"""Read-only planning drafts. Only the normal project gates select work."""

import re
from collections import defaultdict
from pathlib import Path

from . import constraints, trace
from .focus import AREA_LABEL, GOAL_PREFIX, HEADER, areas, plan_line
from .task_metadata import blockers, controls, dependency_text, task_text
from .graph import analyze
from .state import _BOX, StateError, task_paragraph

_LEGACY_SECTIONS = {
    "## Порядок": "## Order",
    "## Продуктовый порядок": "## Product order",
    "## Стратегия": "## Strategy",
    "## Влияние": "## Impact",
}


def _lines(path):
    if path.is_symlink() or path.resolve() != path:
        raise StateError(f"Неоднозначный источник плана {path}")
    if not path.exists():
        return []
    if not path.is_file() or path.stat().st_nlink != 1:
        raise StateError(f"Нужен обычный файл плана {path}")
    return list(trace._lines(path))


def _section(lines, headings, source):
    start = None
    content = []
    for line, text in lines:
        if text.startswith("#"):
            if start:
                break
            if _LEGACY_SECTIONS.get(text, text) in headings:
                start = line
        elif start and text:
            content.append(text)
    if start:
        return {"source": f"{source}:{start}", "excerpt": " ".join(content)[:400]}
    return None


def _documents(root, names, read):
    links = {name: defaultdict(list) for name in names}
    folder = root / "docs/.spydell"
    if folder.resolve() != folder:
        raise StateError("Неоднозначный каталог инициатив")
    maps, orders = {}, {}
    if folder.is_dir():
        for directory in sorted(folder.iterdir()):
            if not directory.is_dir() or not re.fullmatch(r"[\w.-]+", directory.name):
                continue
            for file in ("map.md", "roadmap.md"):
                path = directory / file
                lines = read(path)
                if not lines:
                    continue
                key = directory.name
                maps.setdefault(
                    key, next((t[2:] for _, t in lines if t.startswith("# ")), key)
                )
                if file == "roadmap.md" and (
                    order := _section(
                        lines,
                        {"## Order", "## Product order", "## Strategy"},
                        path.relative_to(root),
                    )
                ):
                    orders[key] = order
                for line, text in lines:
                    for change in re.findall(
                        r"\bopenspec/changes/([\w.-]+)(?=/|[)`#]|$)", text
                    ):
                        if change in links:
                            links[change][key].append(
                                f"{path.relative_to(root)}:{line}"
                            )
    return maps, links, orders


def _tasks(path, lines, label=None):
    label = label or path.name
    initiative = epic = None
    epics, opened, issues = {}, [], []
    entries = defaultdict(list)
    total = 0
    for line, text in lines:
        if match := HEADER.fullmatch(plan_line(text)):
            if match[2] == "Initiative":
                initiative, epic = match[3], None
            elif match[2] == "Epic":
                epic = match[3]
                if not initiative:
                    issues.append(f"{label}:{line} — проверьте дерево")
                entries[epic].append(
                    {
                        "initiative": initiative,
                        "title": match[4],
                        "source": f"{label}:{line}",
                    }
                )
        elif text.startswith("MVP:") and epic:
            entries[epic][-1].setdefault("targets", {})[f"{label}:{line}"] = (
                text.partition(":")[2].strip()
            )
        elif box := _BOX.match(text):
            total += 1
            if (box[1] or '').lower() != 'x':
                opened.append((line, box[2].strip()))
    conflicts = {}
    for key, records in entries.items():
        for record in records:
            targets = record.pop("targets", {})
            if len(targets) == 1:
                record["mvp"] = next(iter(targets.values()))
            elif targets:
                record["mvp_conflict"] = targets
                issues.append(f"Повтор MVP эпика {key} — {', '.join(targets)}")
        if len(records) == 1:
            epics[key] = records[0]
        else:
            conflicts[key] = records
            sources = ", ".join(
                f"{r['initiative'] or '?'} ({r['source']})" for r in records
            )
            issues.append(f"Повтор эпика {key} — {sources}")
    return {
        "epics": epics,
        "conflicts": conflicts,
        "total": total,
        "remaining": len(opened),
        "first_open": [f"{label}:{n} — {text[:150]}" for n, text in opened[:2]],
        "issues": issues,
    }


GOAL_FILES = ("docs/product-map.md", "docs/PROGRESS.md")


def project_goal(root, change=None):
    """Resolve declarations only. A task description is never a fallback goal."""
    goals = defaultdict(list)
    files = [*GOAL_FILES, "openspec/priorities.md"]
    if change:
        from .task_files import files as task_files
        files.extend(p.relative_to(root).as_posix() for p in task_files(root, change))
    for file in files:
        for n, line in _lines(root / file):
            if plan_line(line).startswith(GOAL_PREFIX):
                text = line.partition(":")[2].strip()
                if text not in ("", "?"):
                    goals[text].append(f"{file}:{n}")
    if not goals:
        return {"status": "missing"}
    if len(goals) > 1:
        return {"status": "conflict", "candidates": dict(goals)}
    text, sources = next(iter(goals.items()))
    return {"status": "declared", "text": text, "sources": sources}


def draft(root, names, holds, *, sources=None):
    """Gather addresses, never infer value or authorization from mention frequency."""

    def read(path):
        lines = _lines(path)
        if sources is not None and lines:
            sources[path] = lines
        return lines

    maps, links, orders = _documents(root, names, read)
    goals = defaultdict(list)
    signals = []
    for file in GOAL_FILES:
        for n, text in read(root / file):
            source = f"{file}:{n}"
            if plan_line(text).startswith(GOAL_PREFIX):
                goals[text.partition(":")[2].strip()].append(source)
            elif re.search(
                r"First scenario|on hold|paused|suspended|resumed|Первый сценарий|на паузе|приостановлен|возобновл[её]н",
                text,
                re.IGNORECASE,
            ):
                signals.append({"source": source, "text": text[:220]})
            for name in re.findall(r"\bopenspec/changes/([\w.-]+)/", text):
                if name in links:
                    links[name][""].append(source)
    changes = {}
    rows = []
    warnings = []
    for name in names:
        directory = root / "openspec/changes" / name
        proposal = directory / "proposal.md"
        source = read(proposal)
        declared = set()
        missing = []
        for line, text in source:
            text = re.sub(r"^(- )?Инициатива\b", r"\1Initiative", text)
            for key in sorted(set(re.findall(r"\bdocs/\.spydell/([\w.-]+)/", text))):
                if re.match(r"^(?:- )?Initiative\b", text):
                    declared.add(key)
                    linked = f"docs/.spydell/{key}/map.md"
                    if key not in maps or (
                        linked in text and not (root / linked).is_file()
                    ):
                        missing.append(
                            f"proposal.md:{line} — нет карты инициативы {key}"
                        )
                if key in maps:
                    links[name][key].insert(
                        0, f"openspec/changes/{name}/proposal.md:{line}"
                    )
        from .task_files import files as task_files
        task_paths = task_files(root, name)
        parsed = [(path, read(path)) for path in task_paths]
        if parsed:
            first, content = parsed[0]
            item = _tasks(first, content, first.relative_to(directory).as_posix())
        else:
            item = _tasks(directory / 'tasks.md', [])
            item['task_files'] = []
        for path, content in parsed[1:]:
            extra = _tasks(path, content, path.relative_to(directory).as_posix())
            item['total'] += extra['total']
            item['remaining'] += extra['remaining']
            item['first_open'] = (item['first_open'] + extra['first_open'])[:2]
            item['issues'].extend(extra['issues'])
            for key, records in extra['conflicts'].items():
                if previous := item['epics'].pop(key, None):
                    records = [previous, *records]
                item['conflicts'].setdefault(key, []).extend(records)
            for key, epic in extra['epics'].items():
                previous = item['epics'].get(key)
                if previous and any(previous.get(k) != epic.get(k) for k in ('initiative', 'title', 'mvp') if previous.get(k) and epic.get(k)):
                    item['conflicts'][key] = [previous, epic]
                    del item['epics'][key]
                    item['issues'].append(f'Противоречивый эпик {key} в файлах задач')
                elif not previous and key not in item['conflicts']:
                    item['epics'][key] = epic
                elif previous and not previous.get('mvp') and epic.get('mvp'):
                    previous['mvp'] = epic['mvp']
        if parsed and task_paths != [directory / 'tasks.md']:
            item['task_files'] = [p.relative_to(directory).as_posix() for p, _ in parsed]
        changes[name] = item
        item["issues"].extend(missing)
        item["prerequisites"] = _section(
            source, {"## Predecessor Outcomes"}, proposal.relative_to(root)
        )
        item["conditions"] = {
            f"{path.relative_to(directory)}:{n}": m[1]
            for path, lines in parsed for n, t in lines
            if (m := re.search(r"\bblocked-by:\s*([^;)]+)", blockers(t), re.IGNORECASE))
            and re.search(r"[a-zа-я]", m[1], re.IGNORECASE)
            and m[1].strip().lower() != "none"
        }
        refs = links[name]
        item["mentions"] = refs.pop("", [])[:3]
        item["initiatives"] = {
            k: list(dict.fromkeys(v)) for k, v in sorted(refs.items())
        }
        if declared:
            item["declared"] = sorted(declared)
        item["archives"] = constraints.archives(directory)
        item["hold"] = holds.get(name)
        if item["hold"]:
            continue
        for path, lines in parsed:
            for n, text in lines:
                if plan_line(text).startswith(GOAL_PREFIX):
                    goals[text.partition(":")[2].strip()].append(
                        f"openspec/changes/{name}/{path.relative_to(directory)}:{n}"
                    )
        if item["epics"] or item["conflicts"]:
            for key in item["conflicts"]:
                rows.append(("?", name + "/" + key))
            for key, epic in item["epics"].items():
                rows.append((epic["initiative"] or "?", name + "/" + key))
        else:
            choices = declared or refs
            initiative = (
                next(iter(choices)) if len(choices) == 1 and not missing else "?"
            )
            if initiative == "?":
                item["issues"].append("Ведущему уточнить инициативу")
            rows.append((initiative, name + "/main"))
        warnings.extend(f"- {name} — {issue}" for issue in item["issues"])
    goal = next(iter(goals)) if len(goals) == 1 else "?"
    markdown = [
        f"Project goal: {goal or '?'}",
        "",
        "| Initiative | Epic | Priority | Requires MVP |",
        "|---|---|---|---|",
    ]
    for initiative, key in sorted(rows):
        markdown.append(f"| {initiative} | {key} | ? | ? |")
    if warnings:
        markdown.extend(["", "## Clarify before saving", *warnings])
    return {
        "goals": dict(goals),
        "signals": signals[:8],
        "initiatives": maps,
        "roadmaps": orders,
        "changes": changes,
        "markdown": "\n".join(markdown) + "\n",
    }


def _legacy_areas(headers, number, task):
    """Propose only concrete paths. A missing or ambiguous scope stays unknown."""
    if AREA_LABEL.search(controls(task["description"])):
        return None
    paths = set()
    for line in constraints.annotations(headers, number, task):
        for match in re.finditer(r"\ballowed-paths:\s*([^;)\n]*)", line, re.IGNORECASE):
            for token in match[1].split(","):
                value = token.strip()
                if value.startswith("`") and value.endswith("`"):
                    value = value[1:-1]
                if not re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*/?", value):
                    return None
                paths.add(value.rstrip("/"))
    if paths:
        field = "Areas: [" + ", ".join(sorted(paths)) + "]"
        if areas(field):
            return field
    return None


def task_draft(state, selection):
    """Propose a canonical tree only for a single, intact, unmarked task list."""
    if (
        selection.get("hold")
        or len(selection["epics"]) != 1
        or state.apply.get("unavailableTrackingFiles")
    ):
        return None
    item = next(iter(selection["epics"].values()))
    tasks = state.apply.get("tasks", [])
    path = state.directory / "tasks.md"
    if not tasks or any(Path(t["sourcePath"]) != path for t in tasks):
        return None
    graph = analyze(tasks, directory=state.directory)
    if graph["issues"]:
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    visible = dict(_lines(path))
    if any(
        t.startswith((GOAL_PREFIX, "Main epic:", "MVP:", "Acceptance:"))
        or HEADER.fullmatch(t)
        for t in map(plan_line, visible.values())
    ):
        return None
    initiative = item["initiative_id"]
    epic = item["epic"]
    if not re.fullmatch(r"[\w.-]+", initiative) or initiative == epic:
        return None
    groups = {}
    heading = None
    for number, text in visible.items():
        if "blocked-by:" in text.lower():
            lines[number - 1] = blockers(lines[number - 1])
        if plan_line(text).startswith("Requires archive:"):
            lines[number - 1] = plan_line(lines[number - 1])
        elif constraints._condition(text).startswith("Provisional: tasks wait for archive "):
            lines[number - 1] = constraints._condition(lines[number - 1])
        if re.match(r"^#{1,4} ", text):
            heading = number
        if _BOX.match(text):
            groups.setdefault(heading, number)
    if any(t.strip().startswith(("```", "~~~")) for t in lines):
        return None
    if len(tasks) != sum(bool(_BOX.match(t)) for t in visible.values()):
        return None
    headers = constraints.group_headers(state.directory, tasks)
    for task in tasks:
        n = task["line"]
        if n not in visible:
            return None
        _, _, end = task_paragraph(lines, n)
        rendered = task_text("\n".join(lines[n - 1:end])).split("\n")
        if len(rendered) != end - n + 1:
            return None  # A field spanning lines would move the remaining source addresses.
        lines[n - 1:end] = rendered
        if graph["mode"] == "legacy":
            number = task["description"].split()[0]
            parents = graph["dependencies"][number]
            # A bare blocked-by field consumes text up to a delimiter.
            if re.search(r"\bblocked-by:[^;)\n]*$", task["description"], re.IGNORECASE):
                lines[end - 1] += ";"
            lines[end - 1] += f" {dependency_text(parents)}."
            if scope := _legacy_areas(headers, number, task):
                lines[end - 1] += " " + scope
    if not groups:
        return None
    if any(f"G{i}" in (initiative, epic) for i in range(1, len(groups) + 1)):
        return None
    for index, (line, first) in reversed(list(enumerate(groups.items(), 1))):
        title = blockers(visible[line]).lstrip("# ") if line else "Working scenario"
        group = f"#### Task G{index} — {title}"
        if line:
            lines[line - 1] = group
        else:
            lines.insert(first - 1, group)
    first = min(line or start for line, start in groups.items()) - 1
    lines[first:first] = [
        "Project goal: " + selection["goal"],
        "Main epic: " + epic,
        f"## Initiative {initiative} — {initiative}",
        f"### Epic {epic} — {state.directory.name}",
        "MVP: ?",
    ]
    return {
        "markdown": "\n".join(lines) + "\n",
        "mode": graph["mode"],
        "unconfirmed": graph["unconfirmed"],
        "next": "Указать пользу и MVP. Проверить пункты без явных связей, области записи, общие ресурсы и приёмку. Сохранить только после проверки.",
    }
