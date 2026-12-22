"""Inspect incoming Markdown links using the reader's existing scope and path checks."""

import hashlib
import re
from pathlib import Path
from urllib.parse import unquote

from . import links
from .index import Index, _Query, allowed, historical
from .state import Project, identifier


def _references(text):
    for ref in links.occurrences(text):
        if not re.match(r"^(?:[\w+.-]+:|/)", ref.target):
            yield ref.line, ref.column, ref.target, ref.relation


def incoming(project: Project, change: str, paths: list[str]) -> dict:
    """Return one occurrence per address, never rewriting sources or inferring consent."""
    project.context()
    query = _Query(Index(project.planning), identifier(change), False)

    def permitted(path):
        return not path.startswith("openspec/changes/") or path.startswith(query.prefix)

    if not paths:
        raise ValueError("Укажите прежний или новый путь через --path")
    targets = {str(Path(path)) for path in paths}
    for path in targets:
        p = Path(path)
        # An explicit archive address can be a target, never a search root.
        if (
            p.is_absolute()
            or not p.parts
            or not all(allowed(x) for x in p.parts)
            or not (permitted(path) or path.startswith("openspec/changes/archive/"))
        ):
            raise ValueError(f"Недоступная цель {path}")

    locations = []
    revisions = {}

    def read(path, anchor="", source=""):
        parts = query.read(path, anchor, source)
        if path in query.documents and path not in revisions:
            text = query.documents[path][0]
            revisions[path] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return parts

    for path in query.files():
        if not path.endswith(".md") or not permitted(path) or historical(path):
            continue
        read(path, source=path)
        if path not in query.documents:
            continue
        for line, column, url, relation in _references(query.documents[path][0]):
            address, _, anchor = url.partition("#")
            target = links.target(path, address)
            if target not in targets:
                continue
            parts = read(target, anchor, f"{path}:{line}:{column}")
            locations.append(
                {
                    "path": path,
                    "line": line,
                    "column": column,
                    "source_revision": revisions[path],
                    "url": url,
                    "relation": relation,
                    "target": target,
                    "anchor": unquote(anchor),
                    "target_revision": revisions.get(target),
                    "resolved": bool(parts),
                    "target_line": parts[0].line if parts else None,
                }
            )
    return {
        "change": change,
        "root": str(project.planning),
        "targets": sorted(targets),
        "locations": locations,
        "issues": query.issues,
        "authorized": False,
        "scope": (
            "Прямые относительные ссылки Markdown в индексе проекта и выбранном "
            "пакете. За пределами поиска — код, другие изменения, архивы, "
            "несвязанные документы и ссылки по меткам. Проверьте их отдельно."
        ),
    }
