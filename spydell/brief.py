"""Small, source-linked views of an unranked backlog. Never select work."""

import re
from collections import defaultdict
from itertools import combinations

from . import constraints
from .discovery import _legacy_areas, _lines, _section
from .focus import areas, overlaps
from .graph import analyze
from .readiness import assess
from .state import _BOX, task_paragraph


def _clip(text, limit):
    return text if len(text) <= limit else text[:limit] + "…"


def _terms(text):
    # Prefix matching also covers common inflections. Used only for reading order.
    return {
        word[:5] for word in re.findall(r"\w{4,}", text.casefold().replace("ё", "е"))
    }


def _passages(path, terms, count):
    """Rank short contiguous windows, never bridge examples or hidden comments."""
    lines = _lines(path)
    hits = []
    for i, (n, line) in enumerate(lines):
        if not line:
            continue
        chunk = [line]
        for j, text in lines[i + 1 : i + 4]:
            if j != n + len(chunk) or not text or text.startswith("#"):
                break
            chunk.append(text)
        quote = _clip(" ".join(chunk), 360)
        score = len(terms & _terms(quote))
        if score:
            hits.append((-score, n, n + len(chunk) - 1, quote))
    chosen = []
    for _, start, end, quote in sorted(hits):
        if any(start <= b and a <= end for a, b, _ in chosen):
            continue
        chosen.append((start, end, quote))
        if len(chosen) == count:
            break
    return [f"{path.name}:{a}–{b} {q}" for a, b, q in sorted(chosen)]


def _predecessors(directory, item):
    section = item["prerequisites"]
    if not section:
        return []
    start = int(section["source"].rsplit(":", 1)[1])
    rows = []
    table = False
    for n, line in _lines(directory / "proposal.md"):
        if n <= start:
            continue
        if line.startswith("#"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not line.startswith("|"):
            table = False
            if line:
                rows.append(f"{n} {_clip(line, 215)}")
        elif cells[:3] == ["Предпосылка", "Нужно", "Граница"]:
            table = True
        elif table and len(cells) == 4 and re.search(r"\w", cells[0]):
            rows.append(f"{n} {cells[0]} → {cells[2]} ({_clip(cells[3], 56)})")
    if rows:
        return rows[:10] + (["…"] if len(rows) > 10 else [])
    return [f"{start} {_clip(section['excerpt'], 220)}"]


def _backlog(directory, item, terms, matches, scopes):
    name = directory.name
    report = {
        key: item[key]
        for key in ("declared", "epics", "conflicts", "archives", "issues")
        if item.get(key)
    }
    report["links"] = {k: v[0] for k, v in item["initiatives"].items()}
    report["open"] = f"{item['remaining']}/{item['total']}"
    if item["hold"]:
        return report
    if requirements := _predecessors(directory, item):
        report["proposal.md"] = requirements

    path = directory / "tasks.md"
    lines = _lines(path)
    visible = dict(lines)
    contents = [visible.get(n, "") for n in range(1, max(visible, default=0) + 1)]
    tasks = []
    for n, text in lines:
        if _BOX.match(text):
            done, description, _ = task_paragraph(contents, n)
            tasks.append(
                {
                    "sourcePath": "tasks.md",
                    "line": n,
                    "done": done,
                    "description": description,
                }
            )
    graph = analyze(tasks, directory=directory)
    if graph["issues"]:
        report.setdefault("issues", []).extend(graph["issues"])
    if graph["unconfirmed"]:
        report["unconfirmed"] = graph["unconfirmed"]
    headers = constraints.group_headers(directory, tasks)
    opened = set()
    details = []
    for task in tasks:
        if task["done"]:
            continue
        text = task["description"]
        if not re.match(r"^\d+(?:\.\d+)*(?:\s|$)", text):
            continue
        number = text.split()[0]
        group = number.partition(".")[0]
        opened.add(group)
        source = f"{task['line']} {_clip(text, 115)}"
        score = len(terms & _terms(text))
        if score and not item["archives"] and not graph["issues"]:
            matches.append((-score, name, task["line"], source))
        if (
            len(details) < 2
            or score >= 2
            or "blocked-by:" in text.lower()
            or "Зависит от" in text
            or "allowed-paths:" in text.lower()
        ):
            details.append(source)
        field = _legacy_areas(headers, number, task)
        paths = areas(field or text)
        repos = {
            m[1]
            for line in constraints.annotations(headers, number, task)
            if (m := re.search(r"\brepository:\s*([\w.-]+)", line))
        }
        if paths and len(repos) == 1:
            key = number if "allowed-paths:" in text.lower() or not field else group
            scopes[repos.pop()][f"{name}:{key}"].update(paths)

    groups = []
    for n, line in lines:
        m = re.match(r"^#{1,4} (?:Задача [\w.-]+ — )?(\d+)\.?\s+", line)
        if (
            m
            and m[1] in opened
            and ("blocked-by:" in line.lower() or "repository:" in line.lower())
        ):
            groups.append(f"{n} {line.lstrip('# ')}")
    if groups:
        report["groups"] = groups
    if details:
        report["tasks.md"] = details[:8] + (["…"] if len(details) > 8 else [])
    if not report["links"] and not item.get("declared"):
        report["impact"] = _section(
            _lines(directory / "proposal.md"),
            {"## Impact", "## Влияние"},
            "proposal.md",
        )
    return report


def _conflicts(scopes):
    conflicts = []
    for repo, entries in scopes.items():
        for (prior, left), (label, right) in combinations(entries.items(), 2):
            pair = next(
                ((a, b) for a in sorted(left) for b in sorted(right) if overlaps(a, b)),
                None,
            )
            if pair:
                conflicts.append(f"{repo}: {prior} {pair[0]} ↔ {label} {pair[1]}")
                if len(conflicts) == 20:
                    return [*conflicts, "…"]
    return conflicts


def summarize(project, queue, goal, build):
    if "draft" not in queue:
        raise ValueError("Очередь уже задана. Используйте check next без --brief")
    draft = queue["draft"]
    terms = _terms(goal)
    matches = []
    scopes = defaultdict(lambda: defaultdict(set))
    changes = {
        name: _backlog(
            project.planning / "openspec/changes" / name, item, terms, matches, scopes
        )
        for name, item in draft["changes"].items()
    }
    evidence = [f"{s['source']} {s['text']}" for s in draft["signals"]]
    evidence += _passages(project.planning / "docs/PROGRESS.md", terms, 3)
    brief = {
        "goals": draft["goals"],
        "roadmaps": {k: v["source"] for k, v in draft["roadmaps"].items()},
        "changes": changes,
        "overlaps": _conflicts(scopes),
        "match": None,
        "evidence": evidence,
    }
    if matches:
        best, name, _, source = min(matches)
        equal = [f"{k}/tasks.md:{t}" for s, k, _, t in matches if s == best]
        if len(equal) > 1:
            brief["ties"] = equal[:5] + (["…"] if len(equal) > 5 else [])
        brief["match"] = f"{name}/tasks.md:{source}"
        state = project.read(name)
        review = assess(state, build=build)
        brief["checks"] = review["issues"]
        for file, count in (("proposal.md", 1), ("acceptance/qa-plan.md", 2)):
            evidence += _passages(state.directory / file, terms, count)
    result = {k: v for k, v in queue.items() if k not in ("draft", "unranked")}
    result["brief"] = brief
    result["next"] = (
        "Ведущий сверяет цель, дерево, связи и приоритеты до допуска. "
        "match — совпадение слов с целью, ties — равные варианты. checks и выдержки пакета относятся к match. "
        "groups и tasks.md начинаются с номера строки tasks.md. "
        "unconfirmed — связи уточнить, порядок строк не задаёт зависимость. "
        "overlaps — примеры пересечений явных путей, отсутствие не гарантирует независимость. "
        "Для таблицы используйте check next --markdown."
    )
    return result
