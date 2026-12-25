"""Read explicit holds and prerequisites. Prose never grants a pass."""

import re
from collections import defaultdict

from . import trace
from .focus import plan_line
from .state import StateError, identifier, task_paragraph, within
from .task_metadata import blockers


_STATUS = {
    "заморожен": "frozen", "на паузе": "paused", "отменён": "canceled",
}
_LEGACY_STATUS = re.compile(r"^Статус: (заморожен|на паузе|отменён)\b", re.I)
_LEGACY_SUPERSEDED = re.compile(r"^Замен[её]н(?:а|о)? (?:change |пакетом )", re.I)
_LEGACY_WAIT = re.compile(r"^(- )?Предварительн(?:ый|о): задачи не начинаются до архива ")


def _condition(text):
    text = _LEGACY_STATUS.sub(lambda m: "Status: " + _STATUS[m[1].casefold()], text)
    text = _LEGACY_SUPERSEDED.sub("Superseded by change ", text)
    return _LEGACY_WAIT.sub(r"\1Provisional: tasks wait for archive ", text)


def hold(directory):
    path = directory / "proposal.md"
    if not path.is_file():
        return None
    if path.resolve() != path or path.stat().st_nlink != 1:
        raise StateError(f"Неоднозначный источник решения {path}")
    for line, text in trace._lines(path):
        status = text.lstrip("> ").replace("**", "")
        if re.match(
            r"^(?:Superseded by change |Status: (?:frozen|paused|canceled)\b)",
            _condition(status),
            re.IGNORECASE,
        ):
            return f"proposal.md:{line} — {status}"
    return None


def _archive_names(directory):
    """Resolve an explicit start condition against the proposal's predecessor table."""
    required = {}
    path = directory / "proposal.md"
    if path.is_file():
        aliases = defaultdict(set)
        section = False
        for _, text in trace._lines(path):
            if text.startswith("#"):
                section = text == "## Predecessor Outcomes"
            if section and (row := re.match(r"^\|\s*([\w.-]+)\s+`([^`]+)`\s*\|", text)):
                aliases[row[1]].add(row[2])
            if match := re.match(
                r"^(?:- )?Provisional: tasks wait for archive ([\w-]+)\b",
                _condition(text.replace("**", "")),
            ):
                required[match[1]] = None
        for name in required:
            choices = aliases[name]
            if len(choices) == 1:
                required[name] = identifier(next(iter(choices)))
    from .task_files import files as task_files
    paths = (task_files(directory.parents[2], directory.name)
             if directory.parent.name == 'changes' and directory.parent.parent.name == 'openspec'
             else [directory / 'tasks.md'] if (directory / 'tasks.md').is_file() else [])
    for path in paths:
        for _, text in trace._lines(path):
            if plan_line(text).startswith("Requires archive:"):
                name = identifier(text.partition(":")[2].strip())
            elif m := re.match(
                r"Provisional: tasks wait for archive `([^`]+)`", _condition(text)
            ):
                name = identifier(m[1])
            else:
                continue
            required[name] = name
    return required


def archives(directory):
    missing = set()
    for alias, name in _archive_names(directory).items():
        if not name or not archived(directory.parent, name):
            missing.add(name or f"уточнить {alias}")
    return sorted(missing)


def archived(changes, name):
    active = changes / name
    folder = changes / "archive"
    if (
        active.exists()
        or active.is_symlink()
        or not folder.is_dir()
        or folder.resolve() != folder
    ):
        return False
    matches = [
        p
        for p in folder.iterdir()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}-" + re.escape(name), p.name)
    ]
    if len(matches) != 1:
        return False
    from .task_files import files as task_files
    try:
        paths = task_files(changes.parents[1], name, directory=matches[0])
        lines = [text for path in paths for _, text in trace._lines(path)]
    except (StateError, OSError):
        return False
    from .state import _BOX
    boxes = [m for text in lines if (m := _BOX.match(text))]
    return bool(boxes) and all((m[1] or '').lower() == 'x' for m in boxes)


def _fields(text):
    for m in re.finditer(r"\bblocked-by:\s*([^;)\n]*)", blockers(text), re.IGNORECASE):
        for value in m[1].split(","):
            token = value.strip()
            if token.startswith("`") and token.endswith("`"):
                token = token[1:-1]
            if token.lower() not in ("none", "—"):
                yield token or "пустое условие"


def group_headers(directory, tasks):
    """Index headings by group (str), indented task metadata by source line (int)."""
    groups = defaultdict(list)
    if directory is not None:
        directory = directory.resolve()
        positions = defaultdict(list)
        for task in tasks:
            positions[task["sourcePath"]].append(task["line"])
        for source, numbers in positions.items():
            path = within(directory, directory / source)
            if path.is_file():
                visible = dict(trace._lines(path, preserve_indent=True))
                for line in visible.values():
                    if match := re.match(
                        r"^#{1,4} (?:Task [\w.-]+ — )?(\d+)\.?\s+", plan_line(line.lstrip())
                    ):
                        groups[source, match[1]].append(line.strip())
                # Preserve native OpenSpec descriptions. Child bullets belong only
                # to the immediately preceding checkbox, never the entire group.
                lines = [
                    visible.get(n, "") for n in range(1, max(visible, default=0) + 1)
                ]
                for n in numbers:
                    if n not in visible:
                        continue
                    _, _, end = task_paragraph(lines, n)
                    indent = len(lines[n - 1]) - len(lines[n - 1].lstrip())
                    while end < len(lines):
                        raw = lines[end]
                        if len(raw) - len(raw.lstrip()) <= indent or not re.match(
                            r"^[-*+]\s+(?:repository|blocked-by|allowed-paths):",
                            raw.lstrip(),
                            re.IGNORECASE,
                        ):
                            break
                        groups[source, n].append(raw.strip())
                        end += 1
    return groups


def annotations(groups, number, task):
    key = task["sourcePath"], number.split(".")[0]
    return [
        *groups[key],
        task["description"],
        *groups.get((task["sourcePath"], task["line"]), ()),
    ]


def fields(groups, number, task):
    return dict.fromkeys(
        value for text in annotations(groups, number, task) for value in _fields(text)
    )


def requirements(directory, tasks, *, groups=None):
    """Keep package-external conditions scoped to their numbered group or task."""
    if groups is None:
        groups = group_headers(directory, tasks)
    names = _archive_names(directory)
    links, conditions = defaultdict(list), defaultdict(list)
    for task in tasks:
        text = task["description"]
        if not text.split():
            continue
        n = text.split()[0]
        for value in fields(groups, n, task):
            if value.startswith("archive ") and value.removeprefix("archive ") in names:
                continue  # Covered by the package-level archive requirement.
            if re.fullmatch(r"\d+(?:\.\d+)*", value):
                continue  # Local order is validated by graph.analyze.
            if re.fullmatch(r"[\w.-]+:\d+(?:\.\d+)*", value):
                links[n].append(value)
            else:
                conditions[n].append(value)
    return dict(links), dict(conditions)
