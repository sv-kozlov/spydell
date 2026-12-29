"""Addresses in existing Markdown. A reference never implies test success or priority."""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from . import trace
from .domain import RELATIONS

DECISION = re.compile(r"\bR\d+_Q\d+\b|№\s*\d+\b", re.IGNORECASE)
NUMBER = re.compile(r"\b[A-Z]+\d+\b|\b\d+(?:\.\d+)+\b", re.IGNORECASE)
TITLE = re.compile(r"^(#{1,6})\s+(.+)")
TASK = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s*\[(?:\s*[^\]\s]?\s*\](?![([])|\s+\])\s*(\d+(?:\.\d+)*)\b")
# A bare Markdown destination can contain balanced parentheses.
DESTINATION = r"[^\s()]"
for _ in range(32):
    DESTINATION = rf"(?:[^\s()]|\({DESTINATION}*\))"
LINK = re.compile(rf'''\[([^\]\n]*)\]\([ \t]*(?:<([^>]+)>|({DESTINATION}+))(?:\s+(?:"([^"]*)"|'([^']*)'|\(([^()]*)\)))?[ \t]*\)''')
LINES = re.compile(r"L(\d+)(?:-L?(\d+))?", re.IGNORECASE)
RANGE_SEPARATOR = r"(?:[-–—…]|\.{2,3})"
CODE_RANGE = re.compile(rf"\b([A-Z]+)(\d+)\s*{RANGE_SEPARATOR}\s*([A-Z]*)(\d+)\b", re.IGNORECASE)
TASK_RANGE = re.compile(rf"\b\d+(?:\.\d+)+\s*{RANGE_SEPARATOR}\s*\d+(?:\.\d+)+\b")
DECISION_RANGE = re.compile(
    rf"\b(R\d+)_Q(\d+)\s*{RANGE_SEPARATOR}\s*(?:(R\d+)_)?Q?(\d+)\b", re.IGNORECASE
)
NUMBERED_DECISION_RANGE = re.compile(rf"№\s*\d+\s*{RANGE_SEPARATOR}\s*№?\s*\d+")


def target(path, file):
    if not file:
        return path
    return os.path.normpath(os.path.join(os.path.dirname(path), unquote(file)))


def decisions(text):
    return [s.replace(" ", "").upper() for s in DECISION.findall(text)]


def label_ids(text):
    """Expand bounded requirement and decision ranges; ambiguous ranges stay broad."""
    if TASK_RANGE.search(text) or NUMBERED_DECISION_RANGE.search(text):
        return []
    ids = decisions(text)
    if ids:
        if NUMBER.search(DECISION_RANGE.sub("", text)):
            return []
        for match in DECISION_RANGE.finditer(text):
            prefix, start, end_prefix, end = match.groups()
            prefix = prefix.upper()
            end_prefix = end_prefix.upper() if end_prefix else None
            if len(start) > 8 or len(end) > 8:
                return []
            if (end_prefix and end_prefix != prefix) or int(end) < int(start) or (
                int(end) - int(start) > 100
            ):
                return []
            if (start.startswith("0") or end.startswith("0")) and len(start) != len(end):
                return []
            width = len(start) if start.startswith("0") or end.startswith("0") else 0
            ids.extend(
                f"{prefix}_Q{number:0{width}d}"
                for number in range(int(start), int(end) + 1)
            )
        return list(dict.fromkeys(ids))
    ids = [value.upper() for value in NUMBER.findall(text)]
    prefixes = {
        match[0] for value in ids if (match := re.match(r"[A-Z]+", value))
    }
    if len(prefixes) > 1:
        return []
    for match in CODE_RANGE.finditer(text):
        prefix, start, end_prefix, end = match.groups()
        prefix, end_prefix = prefix.upper(), end_prefix.upper()
        if len(start) > 8 or len(end) > 8:
            return []
        if (start.startswith("0") or end.startswith("0")) and len(start) != len(end):
            return []
        width = len(start) if start.startswith("0") or end.startswith("0") else 0
        start, end = int(start), int(end)
        if (end_prefix and end_prefix != prefix) or end < start or end - start > 100:
            return []
        ids.extend(f"{prefix}{number:0{width}d}" for number in range(start, end + 1))
    return list(dict.fromkeys(ids))


def slug(text):
    return re.sub(r"[^\w\s-]", "", text.strip().casefold()).replace(" ", "-")


def links(text):
    for label, bracketed, simple, *_ in LINK.findall(text):
        yield label, bracketed or simple


@dataclass(frozen=True)
class Reference:
    line: int
    column: int
    label: str
    target: str
    title: str
    context: str

    @property
    def relation(self):
        if self.title.startswith("spydell:") and self.title[8:] in RELATIONS:
            return self.title.removeprefix("spydell:")
        return "reference"


def occurrences(text):
    """Read links in Markdown prose, preserving titles and ignoring code examples."""
    fence = None
    lines = []
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})([^\r\n]*)", line)
        if fence:
            if (marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
                    and not marker[2].strip()):
                fence = None
            lines.append(re.sub(r"[^\r\n]", " ", line))
        elif marker and (marker[1][0] != "`" or "`" not in marker[2]):
            fence = marker[1]
            lines.append(re.sub(r"[^\r\n]", " ", line))
        elif "`" not in line or "[" not in line:
            lines.append(line)
        else:
            link_spans = [match.span() for match in LINK.finditer(line)]
            lines.append(re.sub(
                r"(?<![\\`])(`+)(?!`)(.*?)(?<!`)\1(?!`)",
                lambda match: match[0] if any(
                    start <= match.start() < end for start, end in link_spans
                ) else " " * len(match[0]),
                line,
            ))
    prose = "".join(lines)
    previous, last_end, line = 0, 0, 1
    for match in LINK.finditer(prose):
        label, bracketed, simple, double, single, parens = match.groups()
        offset = match.start(2 if bracketed else 3)
        line += prose.count("\n", previous, offset)
        start = prose.rfind("\n", 0, offset) + 1
        # A condition in a different table cell or link does not apply here.
        cell = max(start, last_end, prose.rfind("|", last_end, match.start()) + 1)
        yield Reference(line, offset - start + 1, label, bracketed or simple,
                        double or single or parens or "", prose[cell:match.end(1)])
        previous, last_end = offset, match.end()


def references(text):
    for ref in occurrences(text):
        yield ref.label, ref.target, ref.title


@dataclass(frozen=True)
class Fragment:
    path: str
    line: int
    text: str
    heading: str = ""
    ids: tuple[str, ...] = ()


def parse(path: str, text: str):
    """Keep conditions together with the heading, isolate rows and numbered tasks."""
    lines = text.splitlines()
    is_map = Path(path).name == "map.md"
    decision = None
    starts = {}
    fence = None
    for i, line in enumerate(lines):
        if line.startswith(("```", "~~~")):
            if not fence:
                fence = line[:3]
            elif line.startswith(fence):
                fence = None
        if fence or not line.strip():
            continue
        heading, ids = "", ()
        title = TITLE.match(line)
        task = TASK.match(line)
        if title:
            heading = title[2].rstrip("#").strip()
            code = re.match(
                r"(?:Requirement:\s*)?([A-Z]+\d+)\b", heading, re.IGNORECASE
            )
            if code:
                ids = (code[1].upper(),)
        elif task:
            ids = (task[1],)
        elif not (
            line.startswith("|") or is_map or not starts or lines[i - 1].startswith("|")
        ):
            continue
        if is_map:
            key = line.strip("| ").split("|")[0]
            if title:
                decision = re.match(r"R\d+_Q(\d+)\b", heading, re.I)
                if decision:
                    decision = (i, "№" + decision[1])
            elif decision and re.match(r"^[-*\s]*№\s*\d+", key):
                # The numbered prompt belongs to this entry even before its answer.
                start, number = decision
                if decisions(key)[:1] == [number]:
                    name, codes = starts[start]
                    starts[start] = name, (*codes, number)
                    continue
                decision = None
            if re.match(
                r"^(?:[-*#\s]*)(?:Решение\s*)?(?:R\d+_Q\d+|№)", key, re.IGNORECASE
            ):
                ids = tuple(
                    decisions(
                        "|".join(line.lstrip("|").split("|")[:2])
                        if line.startswith("|")
                        else key
                    )[:2]
                )
            elif not title and not line.startswith("|") and starts:
                continue
        starts[i] = (heading, ids)
    for (i, (heading, ids)), end in zip(starts.items(), [*starts, len(lines)][1:]):
        yield Fragment(path, i + 1, "\n".join(lines[i:end]).rstrip(), heading, ids)


def explicit_anchor_lines(text, anchor):
    """Find actual HTML anchors, excluding fenced examples and comments."""
    pattern = re.compile(r'<a\s+id=["\']' + re.escape(anchor) + r'["\']\s*></a>')
    fence = None
    comment = False
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r'^\s*(`{3,}|~{3,})', line)
        if marker:
            if fence is None:
                fence = marker[1][0]
            elif marker[1][0] == fence:
                fence = None
            continue
        if fence:
            continue
        visible = ''
        while line:
            if comment:
                if '-->' not in line:
                    break
                line = line.split('-->', 1)[1]
                comment = False
            elif '<!--' in line:
                before, line = line.split('<!--', 1)
                visible += before
                comment = True
            else:
                visible += line
                break
        visible = re.sub(r'(`+).*?\1', '', visible)
        found.extend([number] * len(pattern.findall(visible)))
    return found


def with_anchor(old: str, new: str, text: str) -> str:
    """Keep links to a renamed section working without editing the referring files."""
    def heading_slug(line):
        return slug(TITLE.match(line)[2].rstrip("#").strip())

    before, after = heading_slug(old), heading_slug(new)
    if before == after:
        return new
    headings = [heading_slug(line) for _, line in trace.acceptance_lines(text) if TITLE.match(line)]
    if (headings.count(before) != 1 or after in headings
            or any(explicit_anchor_lines(text, value) for value in (before, after))):
        raise ValueError(f"Ambiguous heading: {old.strip()}")
    heading = new.rstrip("\r\n")
    ending = new[len(heading):]
    newline = ending or ("\r\n" if "\r\n" in text else "\n")
    return f'{heading}{newline}<a id="{before}"></a>{ending}'


def address(path, text, parts, anchor):
    """Resolve a file, line range or section. Ambiguous headings stay ambiguous."""
    anchor = unquote(anchor)
    if not anchor:
        return parts
    # Explicit HTML anchors remain stable when headings or table rows move.
    lines = text.splitlines()
    explicit = explicit_anchor_lines(text, anchor)
    if explicit:
        if len(explicit) != 1 or any(p.heading and slug(p.heading) == slug(anchor) for p in parts):
            return []
        number = explicit[0]
        containing = [p for p in parts if p.line <= number <= p.line + p.text.count('\n')]
        if containing and containing[0].line == number:
            return containing
        # A stable anchor immediately under a heading belongs to that heading.
        preceding = containing[0] if containing and containing[0].heading and all(
            not line.strip() or re.fullmatch(r"""<a\s+id=["'][^"']+["']\s*></a>""", line.strip())
            for line in lines[containing[0].line:number - 1]
        ) else None
        following = preceding or next((p for p in parts if p.line > number), None)
        if following and following.heading:
            start = parts.index(following)
            title = TITLE.match(following.text.splitlines()[0])
            depth = len(title[1])
            end = start + 1
            while end < len(parts):
                candidate = TITLE.match(parts[end].text.splitlines()[0]) if parts[end].text else None
                if candidate and len(candidate[1]) <= depth:
                    break
                end += 1
            return parts[start:end]
        return [following] if following else containing
    if match := LINES.fullmatch(anchor):
        start, end = int(match[1]), int(match[2] or match[1])
        if 1 <= start <= end <= len(lines):
            return [Fragment(path, start, "\n".join(lines[start - 1 : end]))]
        return []
    found = [
        i for i, p in enumerate(parts) if p.heading and slug(p.heading) == slug(anchor)
    ]
    if len(found) != 1:
        return []
    start = found[0]
    title = TITLE.match(parts[start].text.splitlines()[0])
    depth = len(title[1]) if title else 6
    end = start + 1
    while end < len(parts):
        candidate = TITLE.match(parts[end].text.splitlines()[0]) if parts[end].text else None
        if candidate and len(candidate[1]) <= depth:
            break
        end += 1
    return parts[start:end]


def labelled_sections(parts, ids):
    """Keep matched headings and their nested material, without unrelated sections."""
    chosen = set()
    for pos, part in enumerate(parts):
        if not set(ids).intersection(fragment_ids(part)):
            continue
        chosen.add(pos)
        title = TITLE.match(part.text.splitlines()[0]) if part.text else None
        if not title:
            continue
        depth = len(title[1])
        for later in range(pos + 1, len(parts)):
            child = parts[later]
            heading = TITLE.match(child.text.splitlines()[0]) if child.text else None
            if heading and len(heading[1]) <= depth:
                break
            chosen.add(later)
    return [part for pos, part in enumerate(parts) if pos in chosen]


def fragment_ids(part):
    """Use explicit identifiers in headings, tasks or the first table cell."""
    ids = set(part.ids)
    first = part.text.splitlines()[0] if part.text else ""
    if first.startswith("|"):
        cell = first.lstrip("|").split("|", 1)[0].strip()
        match = re.match(r"^`?([A-Z]+\d+)`?(?=\.|\s|$)", cell, re.IGNORECASE)
        if match:
            ids.add(match[1].upper())
    return ids


def decision_fields(part):
    """Only explicit labels carry meaning. Retain the original fragment as evidence."""
    code = next((v for v in part.ids if v.startswith("R")), None)
    if not code:
        return {}
    result = dict(id=code, end_line=part.line + part.text.count("\n"), answer=None)
    fence = None
    for i, line in enumerate(part.text.splitlines(), part.line):
        if line.startswith(("```", "~~~")):
            fence = None if fence == line[:3] else fence or line[:3]
            continue
        if fence or line.startswith(("    ", "\t")):
            continue
        status = re.match(r"^\*\*(?:Status|Статус):\*\*\s*(.+)", line, re.I)
        if status:
            value = status[1]
            result["status"] = value
            resolved = re.match(r"(?:resolved by|решено в|закрыто решением)\s+(R\d+_Q\d+)\b", value, re.I)
            if resolved:
                result["resolved_by"] = resolved[1].upper()
            inline = re.match(r"(?:answered\.\s*Владелец\s*[—:-]|owner decision\.)\s*(.+)", value, re.I)
            if inline and not re.fullmatch(r"\d{1,2} \w+ \d{4} года\.?", inline[1]):
                result.update(answer=inline[1], answer_line=i)
        answer = re.match(r"^\*\*(?:Ответ владельца|Owner answer)[.:]?\*\*\s*(.+)", line, re.I)
        if answer:
            result.update(answer=answer[1], answer_line=i)
        replacement = re.match(r"^(?:supersedes|заменяет)[: ]+\s*`?(R\d+_Q\d+)\b", line, re.I)
        if replacement:
            result.setdefault("supersedes", []).append(replacement[1].upper())
    return result
