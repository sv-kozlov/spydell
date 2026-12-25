"""Tracked plan items shared by the live dashboard and exported snapshots."""

import re
from pathlib import Path

from . import focus, graph, task_files, trace
from .state import StateError, _BOX, task_paragraph


def tasks(root, path):
    """Preserve partial trees and legacy section headings, even before MVP validation."""
    records = []
    try:
        files = task_files.files(root, path.name, path)
    except StateError as exc:
        return {"items": [], "issues": [str(exc)]}
    for source in files:
        visible = dict(trace._lines(source, preserve_indent=True))
        lines = [visible.get(i, "") for i in range(1, max(visible, default=0) + 1)]
        stack = []
        section = main = ""
        for line, raw in visible.items():
            text = focus.plan_line(raw.strip())
            if text.startswith("Main epic:"):
                main = text.partition(":")[2].strip()
            elif match := focus.HEADER.fullmatch(text):
                depth = len(match[1]) - 2
                stack = stack[:depth]
                section = ""
                if depth == len(stack) and match[2] == focus.HEADINGS[depth]:
                    node = dict(id=match[3], title=match[4], line=line)
                    if depth == 1:
                        node["main"] = main == match[3]
                    stack.append(node)
            elif re.match(r"^#{1,4} ", text):
                stack = []
                section = text.lstrip("# ")
            elif len(stack) == 2 and text.startswith(("MVP:", "Acceptance:")):
                key = "mvp" if text.startswith("MVP:") else "acceptance"
                stack[1][key] = text.partition(":")[2].strip()
            elif _BOX.match(raw):
                done, desc, _ = task_paragraph(lines, line)
                desc = re.sub(r'<a\s+id="[^"]+"></a>', '', desc).strip()
                number = re.match(r"\d+(?:\.\d+)*(?=\s|$)", desc)
                records.append(dict(number=number[0] if number else "", done=done, description=desc,
                                    sourcePath=str(source), line=line, path=stack.copy(), section=section))
    analysis = graph.analyze(records, directory=path)
    for row in records:
        row["sourcePath"] = Path(row["sourcePath"]).relative_to(root).as_posix()
        row["waiting"] = analysis["blocked"].get(row["number"], [])
    return {"items": records, "issues": analysis["issues"]}
