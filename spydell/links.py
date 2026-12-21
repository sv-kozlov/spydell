"""Addresses in existing Markdown. A reference never implies test success or priority."""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

DECISION = re.compile(r"\bR\d+_Q\d+\b|№\s*\d+\b", re.IGNORECASE)
NUMBER = re.compile(r"\b[A-Z]+\d+\b|\b\d+(?:\.\d+)+\b", re.IGNORECASE)
TITLE = re.compile(r"^(#{1,6})\s+(.+)")
TASK = re.compile(r"^\s*[-*] \[[ xX]\]\s+(\d+(?:\.\d+)*)\b")
LINK = re.compile(r'\[([^\]\n]*)\]\((?:<([^>]+)>|([^\s)]+))(?:\s+"[^"]*")?\)')
LINES = re.compile(r"L(\d+)(?:-L?(\d+))?", re.IGNORECASE)


def target(path, file):
    if not file:
        return path
    return os.path.normpath(os.path.join(os.path.dirname(path), unquote(file)))


def decisions(text):
    return [s.replace(" ", "").upper() for s in DECISION.findall(text)]


def slug(text):
    return re.sub(r"[^\w\s.-]", "", text.strip().casefold()).replace(" ", "-")


def links(text):
    for label, bracketed, simple in LINK.findall(text):
        yield label, bracketed or simple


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


def address(path, text, parts, anchor):
    """Resolve a file, line range or section. Ambiguous headings stay ambiguous."""
    anchor = unquote(anchor)
    if not anchor:
        return parts
    if match := LINES.fullmatch(anchor):
        lines = text.splitlines()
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
    end = start + 1
    while end < len(parts) and not parts[end].heading:
        end += 1
    return parts[start:end]
