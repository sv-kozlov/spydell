"""Migrate task and project queue fields in memory, preserving Markdown source."""

from pathlib import Path
import re

from . import assignments, constraints, focus, links, priorities, task_metadata, trace
from .links import with_anchor
from .state import task_paragraph

_INLINE = re.compile(r"(`+).*?\1|<!--[\s\S]*?(?:-->|\Z)|\[[^\]\n]+\]\[[^\]\n]*\]")
_CHILD = re.compile(r"[-*+]\s+(?:repository|allowed-paths|blocked-by):", re.I)
_GROUP = re.compile(r"^#{1,4} (?:Task [\w.-]+ — )?\d+\.?\s+")


def _masked(text):
    def hide(match):
        if re.fullmatch(r"`(?:нет|архив [\w.-]+)`", match[0], re.I):
            return match[0]  # Quoted values in a blocked-by list.
        return "@" * len(match[0])

    return links.LINK.sub(hide, _INLINE.sub(hide, text))


def _fields(text, *, task=False):
    """Match on masked text and splice only the identified labels into the original."""
    view = _masked(text.rstrip())
    edits = []
    if task:
        view, errors = task_metadata.graph_description(view)
        if errors:
            raise ValueError("; ".join(errors))
        deps = task_metadata.dependencies(view)
        if len(deps) > 1 or (deps and deps[0][2] is None):
            raise ValueError("Ambiguous Depends on")
        if deps and (match := task_metadata._LEGACY_DEP.match(text, deps[0][0])):
            label = view[match.start():match.end()]
            if match[2] and "\n" not in match[3]:
                label = label.removesuffix(match[3] + "none") + "none"
            edits.append((*match.span(), label))
        for match in task_metadata._LEGACY_CONTROL.finditer(view):
            if match[0].startswith("["):
                assignments.task_settings(view)
            elif not re.match(r"[ \t]*:\s*\[", view[match.end():]):
                continue
            elif not focus.areas(view):
                raise ValueError("Ambiguous Areas")
            edits.append((*match.span(), task_metadata._ALIASES[match[0].casefold()]))
    for field in task_metadata._BLOCKED_BY.finditer(view):
        for token in task_metadata._LEGACY_BLOCKER.finditer(field[0].rstrip("\r")):
            start = field.start() + token.start(2)
            value = "none" if token[2].casefold() == "нет" else "archive"
            edits.append((start, start + len(token[2]), value))
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start] + value + text[end:]
    return text


def _header(line):
    cells = re.split(r"(?<!\\)\|", line)
    keys = [cell.strip().casefold() for cell in cells]
    normalized = [priorities.PRIORITY_ALIASES.get(key, key) for key in keys]
    if "epic" not in normalized:
        return line
    fields = normalized[1:-1] if not keys[-1] else normalized[1:]
    if len(fields) != 4 or set(fields) != set(priorities.PRIORITY_ALIASES.values()):
        raise ValueError("Ambiguous priorities table")
    for i, key in enumerate(normalized):
        if key != keys[i]:
            label = "Requires MVP" if key == "requires mvp" else key.capitalize()
            cells[i] = cells[i].replace(cells[i].strip(), label, 1)
    return "|".join(cells)


def _task_line(line, text, seen):
    new = focus.plan_line(line)
    if heading := focus.HEADER.fullmatch(new.strip()):
        if focus.HEADINGS[len(heading[1]) - 2] != heading[2] or heading[3] in seen:
            raise ValueError(f"Unexpected level or duplicate ID: {heading[3]}")
        seen.add(heading[3])
    elif line.startswith("#"):
        new = line
    elif constraints._LEGACY_WAIT.match(line):
        return constraints._condition(line)
    elif new.startswith("Pause:"):
        return line
    elif new.startswith((focus.GOAL_PREFIX, "Main epic:")):
        key = new.partition(":")[0] + ":"
        if key in seen:
            raise ValueError(f"Duplicate field: {key}")
        seen.add(key)
    if _GROUP.match(new):
        new = _fields(new)
    if line.startswith("#") and new != line:
        return with_anchor(line, new, text)
    return new


def translate(name: str, text: str) -> str:
    """Return a new document without touching source files."""
    filename = Path(name).name
    if filename not in {"tasks.md", "priorities.md"}:
        return text
    queue = filename == "priorities.md"
    lines = text.splitlines(keepends=True)
    # Nested metadata can be indented four spaces. Only allow it in the
    # immediate children of an actual task, never as a standalone record.
    visible = dict(trace._visible_lines(text, prose=True, inline_placeholder=None))
    result = []
    seen = set()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        stripped = line.lstrip(" \t")
        indent = line[:len(line) - len(stripped)]
        if not visible.get(i) or len(indent.expandtabs(4)) >= 4:
            result.append(line)
            continue
        if not queue and links.TASK.match(line):
            _, _, end = task_paragraph(lines, i)
            result.append(_fields("".join(lines[i - 1:end]), task=True))
            i = end
            while i < len(lines) and visible.get(i + 1):
                child = lines[i].lstrip()
                if len(lines[i]) - len(child) <= len(indent) or not _CHILD.match(child):
                    break
                result.append(_fields(lines[i]))
                i += 1
            continue
        if queue:
            new = focus.plan_line(stripped)
            if stripped.startswith("|") and re.fullmatch(r"\|[ :|\-]+", visible.get(i + 1, "")):
                new = _header(stripped)
            elif not new.startswith((focus.GOAL_PREFIX, "Pause:")):
                new = stripped
        else:
            new = _task_line(stripped, text, seen)
        result.append(indent + new)
    migrated = "".join(result)
    if queue and migrated != text and priorities.priorities_text(text) != priorities.priorities_text(migrated):
        raise ValueError("Project priorities would change")
    return migrated
