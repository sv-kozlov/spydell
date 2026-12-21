"""Read-only planning drafts. Only the normal project gates select work."""

import re
from collections import defaultdict
from pathlib import Path

from . import constraints, trace
from .focus import HEADER
from .graph import analyze
from .state import _BOX, StateError, task_paragraph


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
            if text in headings:
                start = line
        elif start and text:
            content.append(text)
    if start:
        return {"source": f"{source}:{start}", "excerpt": " ".join(content)[:400]}
    return None


def _documents(root, names):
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
                lines = _lines(path)
                if not lines:
                    continue
                key = directory.name
                maps.setdefault(
                    key, next((t[2:] for _, t in lines if t.startswith("# ")), key)
                )
                if file == "roadmap.md" and (
                    order := _section(
                        lines,
                        {"## Порядок", "## Продуктовый порядок", "## Стратегия"},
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


def _tasks(path, lines):
    initiative = epic = None
    epics, opened, issues = {}, [], []
    total = 0
    for line, text in lines:
        if match := HEADER.fullmatch(text):
            if match[2] == "Инициатива":
                initiative, epic = match[3], None
            elif match[2] == "Эпик":
                epic = match[3]
                if epic in epics or not initiative:
                    issues.append(f"tasks.md:{line} — проверьте дерево")
                epics[epic] = {
                    "initiative": initiative,
                    "title": match[4],
                    "source": f"tasks.md:{line}",
                }
        elif text.startswith("MVP:") and epic:
            epics[epic]["mvp"] = text.partition(":")[2].strip()
        elif box := _BOX.match(text):
            total += 1
            if not box[1]:
                opened.append((line, box[2].strip()))
    return {
        "epics": epics,
        "total": total,
        "remaining": len(opened),
        "first_open": [f"{path.name}:{n} — {text[:150]}" for n, text in opened[:2]],
        "issues": issues,
    }


def draft(root, names, holds):
    """Gather addresses, never infer value or authorization from mention frequency."""
    maps, links, orders = _documents(root, names)
    goals = defaultdict(list)
    signals = []
    for file in ("docs/product-map.md", "docs/PROGRESS.md"):
        for n, text in _lines(root / file):
            source = f"{file}:{n}"
            if text.startswith("Цель проекта:"):
                goals[text.partition(":")[2].strip()].append(source)
            elif re.search(
                r"Первый сценарий|на паузе|приостановлен|возобновл[её]н",
                text,
                re.IGNORECASE,
            ):
                signals.append({"source": source, "text": text[:220]})
            for name in re.findall(r"\bopenspec/changes/([\w.-]+)/", text):
                if name in links:
                    links[name][""].append(source)
    changes = {}
    rows = []
    for name in names:
        directory = root / "openspec/changes" / name
        proposal = directory / "proposal.md"
        source = _lines(proposal)
        declared = set()
        for line, text in source:
            for key in set(re.findall(r"\bdocs/\.spydell/([\w.-]+)/", text)):
                if key in maps:
                    if re.match(r"^(?:- )?Инициатива\b", text):
                        declared.add(key)
                    links[name][key].insert(
                        0, f"openspec/changes/{name}/proposal.md:{line}"
                    )
        path = directory / "tasks.md"
        lines = _lines(path)
        item = _tasks(path, lines)
        changes[name] = item
        item["prerequisites"] = _section(
            source, {"## Predecessor Outcomes"}, proposal.relative_to(root)
        )
        item["conditions"] = {
            f"tasks.md:{n}": m[1]
            for n, t in lines
            if (m := re.search(r"\bblocked-by:\s*([^;)]+)", t, re.IGNORECASE))
            and re.search(r"[a-zа-я]", m[1], re.IGNORECASE)
            and m[1].strip().lower() not in ("нет", "none")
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
        for n, text in lines:
            if text.startswith("Цель проекта:"):
                goals[text.partition(":")[2].strip()].append(
                    f"openspec/changes/{name}/tasks.md:{n}"
                )
        if item["epics"]:
            for key, epic in item["epics"].items():
                rows.append((epic["initiative"] or "?", name + "/" + key))
        else:
            choices = declared or refs
            initiative = next(iter(choices)) if len(choices) == 1 else "?"
            if initiative == "?":
                item["issues"].append("Ведущему уточнить инициативу")
            rows.append((initiative, name + "/main"))
    goal = next(iter(goals)) if len(goals) == 1 else "?"
    markdown = [
        f"Цель проекта: {goal or '?'}",
        "",
        "| Инициатива | Эпик | Приоритет | Требует MVP |",
        "|---|---|---|---|",
    ]
    for initiative, key in sorted(rows):
        markdown.append(f"| {initiative} | {key} | ? | ? |")
    return {
        "goals": dict(goals),
        "signals": signals[:8],
        "initiatives": maps,
        "roadmaps": orders,
        "changes": changes,
        "markdown": "\n".join(markdown) + "\n",
    }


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
    graph = analyze(tasks)
    if graph["issues"]:
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    visible = dict(_lines(path))
    if any(
        t.startswith(("Цель проекта:", "Главный эпик:", "MVP:", "Приёмка:"))
        or HEADER.fullmatch(t)
        for t in visible.values()
    ):
        return None
    initiative = item["initiative_id"]
    epic = item["epic"]
    if not re.fullmatch(r"[\w.-]+", initiative) or initiative == epic:
        return None
    groups = {}
    heading = None
    for number, text in visible.items():
        if re.match(r"^#{1,4} ", text):
            heading = number
        if _BOX.match(text):
            groups.setdefault(heading, number)
    if any(t.strip().startswith(("```", "~~~")) for t in lines):
        return None
    if len(tasks) != sum(bool(_BOX.match(t)) for t in visible.values()):
        return None
    for task in tasks:
        n = task["line"]
        if n not in visible:
            return None
        if graph["mode"] == "legacy":
            number = task["description"].split()[0]
            parents = list(graph["dependencies"][number])
            # Retain exact inline edges even on historical, already checked tasks.
            for value in constraints._fields(task["description"]):
                if re.fullmatch(r"\d+(?:\.\d+)*", value) and value not in parents:
                    if value not in graph["dependencies"] or value == number:
                        return None
                    parents.append(value)
            parents = ", ".join(parents) or "— нет"
            _, _, end = task_paragraph(lines, n)
            lines[end - 1] += f" Зависит от {parents}."
    if not groups:
        return None
    if any(f"G{i}" in (initiative, epic) for i in range(1, len(groups) + 1)):
        return None
    for index, (line, first) in reversed(list(enumerate(groups.items(), 1))):
        title = visible[line].lstrip("# ") if line else "Рабочий сценарий"
        group = f"#### Задача G{index} — {title}"
        if line:
            lines[line - 1] = group
        else:
            lines.insert(first - 1, group)
    first = min(line or start for line, start in groups.items()) - 1
    lines[first:first] = [
        "Цель проекта: " + selection["goal"],
        "Главный эпик: " + epic,
        f"## Инициатива {initiative} — {initiative}",
        f"### Эпик {epic} — {state.directory.name}",
        "MVP: ?",
    ]
    return {
        "markdown": "\n".join(lines) + "\n",
        "mode": graph["mode"],
        "next": "Указать пользу и MVP, сверить прямые связи, общие ресурсы и приёмку. Сохранить только после проверки.",
    }
