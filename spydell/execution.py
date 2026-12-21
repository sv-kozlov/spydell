"""Re-identify a single, current OpenSpec row. Only the lead edits the file."""

import hashlib
import re
from pathlib import Path

from .state import Snapshot, StateError, task_paragraph, within


def checkpoint(state: Snapshot, task: str) -> dict | None:
    apply = state.apply
    if not apply["taskTrackingConfigured"] or apply.get("unavailableTrackingFiles"):
        return None
    rows = [
        row
        for row in apply.get("tasks", [])
        if row["description"].split(maxsplit=1)[:1] == [task]
    ]
    if len(rows) != 1:
        return None
    row = rows[0]
    source = within(state.directory, Path(row["sourcePath"]))
    if (
        source != Path(row["sourcePath"])
        or not source.is_file()
        or source.stat().st_nlink != 1
    ):
        raise StateError(f"Недоступен исходный файл задачи {task}")
    data = source.read_bytes()
    lines = data.decode("utf-8").splitlines()
    line = row["line"]
    box = re.fullmatch(
        r"\s*(?:[-*+]|\d+[.)])\s+\[([ xX])\]\s*(.*)",
        lines[line - 1] if 0 < line <= len(lines) else "",
    )
    if not box:
        raise StateError(f"{source}:{line} — заново прочитайте задачу {task}")
    done, description, _ = task_paragraph(lines, line)
    if description != row["description"] or done != row["done"]:
        raise StateError(f"{source}:{line} — заново прочитайте задачу {task}")
    return {
        "task": task,
        "sourcePath": str(source),
        "line": line,
        "description": row["description"],
        "done": row["done"],
        "source_revision": hashlib.sha256(data).hexdigest(),
    }
