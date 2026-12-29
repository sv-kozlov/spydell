"""Read explicit, source-addressed context on the selected task's branch."""

import re
import os
from pathlib import Path
from urllib.parse import unquote

from . import links, trace
from .discovery import _lines
from .focus import HEADER, plan_line
from .state import _BOX

FIELDS = {
    "Goal": "goal", "Цель": "goal",
    "Outcome": "outcome", "Результат": "outcome",
    "Constraints": "constraints", "Ограничения": "constraints",
    "Motivation": "motivation", "Мотивация": "motivation",
    "Participants": "participants", "Участники": "participants",
    "Benefits": "benefits", "Выгоды": "benefits",
    "Resources": "resources", "Ресурсы": "resources",
    "Effects": "effects", "Побочные эффекты": "effects",
    "Findings": "findings", "Находки": "findings",
}
PROJECT_FIELDS = {
    "Project outcome": "outcome", "Результат проекта": "outcome",
    "Project constraints": "constraints", "Ограничения проекта": "constraints",
    "Project motivation": "motivation", "Мотивация проекта": "motivation",
    "Project participants": "participants", "Участники проекта": "participants",
    "Project benefits": "benefits", "Выгоды проекта": "benefits",
    "Project resources": "resources", "Ресурсы проекта": "resources",
    "Project effects": "effects", "Побочные эффекты проекта": "effects",
    "Project findings": "findings", "Находки проекта": "findings",
}


def _value(root, source, value):
    """Resolve one uniquely named Markdown section without following its links."""
    match = links.LINK.fullmatch(value)
    if not match:
        if any(links.occurrences(value)):
            raise ValueError("Ссылка должна занимать поле целиком")
        return value, []
    if (match[4] or match[5] or match[6]) in {"spydell:nav", "spydell:related_to"}:
        raise ValueError("Навигационную ссылку нельзя использовать как источник поля")
    destination = match[2] or match[3]
    name, separator, fragment = destination.partition("#")
    anchor = unquote(fragment)
    if not separator or not anchor or links.LINES.fullmatch(anchor) or "://" in name or Path(name).is_absolute():
        raise ValueError("Укажите локальный файл и имя раздела")
    origin = root / source.rsplit(":", 1)[0]
    target = Path(os.path.abspath(origin.parent / unquote(name))) if name else origin
    if not target.is_relative_to(root) or target.resolve() != target:
        raise ValueError("Источник вне проекта или неоднозначен")
    from .index import Index, _Query
    relative = target.relative_to(root).as_posix()
    parts = relative.split('/')
    current = origin.relative_to(root).parts
    if (target.suffix.lower() != '.md' or not _Query(Index(root), None, False).safe(relative)
        or (parts[:2] == ['openspec', 'changes'] and len(parts) > 2
            and (len(current) < 3 or parts[2] != current[2]))
        or target.stat().st_size > 1_000_000):
        raise ValueError("Источник недоступен в области чтения или слишком велик")
    _lines(target)
    if not target.is_file():
        raise ValueError("Источник недоступен")
    visible = list(trace._lines(target, preserve_indent=True))
    raw = target.read_text(encoding="utf-8").splitlines()
    explicit = links.explicit_anchor_lines('\n'.join(raw), anchor)
    if explicit:
        parts = links.address(str(target), '\n'.join(raw), list(links.parse(str(target), '\n'.join(raw))), anchor)
        if not parts:
            raise ValueError("Раздел не найден или неоднозначен")
        text = '\n\n'.join(part.text for part in parts).strip()
        if not text or len(text) > 6000:
            raise ValueError("Пустой или слишком большой блок")
        return text, [f"{target.relative_to(root)}#{fragment}"]
    headings = []
    for number, line in visible:
        if heading := links.TITLE.match(line):
            headings.append((number, len(heading[1]), heading[2].rstrip("#").strip()))
    matches = [(number, depth) for number, depth, title in headings if links.slug(title) == links.slug(anchor)]
    if len(matches) != 1:
        raise ValueError("Раздел не найден или неоднозначен")
    first, depth = matches[0]
    last = next((number - 1 for number, level, _ in headings if number > first and level <= depth), len(raw))
    text = "\n".join(raw[first - 1:last]).strip()
    if not text or len(text) > 6000:
        raise ValueError("Пустой или слишком большой блок")
    if not any(first < number <= last and line.strip() and not line.startswith("#")
               for number, line in visible):
        raise ValueError("В источнике только заголовок; укажите содержание")
    location = f"{target.relative_to(root)}#{fragment}"
    return text, [location]


def collect(root, directory, task, source=None):
    """Return only explicitly declared facts; do not infer scope or completion."""
    path = Path(source) if source else directory / "tasks.md"
    if not path.is_relative_to(directory) or path.resolve() != path:
        raise ValueError("Файл задачи вне пакета или неоднозначен")
    # Validate the path first, then retain indentation for per-item metadata.
    _lines(path)
    lines = list(trace._lines(path, preserve_indent=True))
    branch = []
    selected = []
    seen_task = False
    current_task = None
    task_indent = 0
    task_fields = {}
    for number, raw in lines:
        line = raw.strip()
        match = HEADER.fullmatch(plan_line(line))
        if match:
            depth = len(match[1]) - 2
            branch = branch[:depth]
            if len(branch) != depth:
                branch = []
                continue
            node = {"id": match[3], "level": ("initiative", "epic", "task_group")[depth],
                    "fields": [], "source": f"{path.relative_to(root)}:{number}"}
            branch.append(node)
            seen_task = False
            current_task = None
        elif line.startswith("#"):
            branch = []
            seen_task = False
            current_task = None
        elif box := _BOX.match(line):
            seen_task = True
            match_id = re.match(r"(\d+(?:\.\d+)+)(?:\s|$)", box[2].strip())
            current_task = match_id[1] if match_id else None
            task_indent = len(raw) - len(raw.lstrip())
            if match_id and match_id[1] == task:
                selected.append((list(branch), number))
        elif current_task and len(raw) - len(raw.lstrip()) > task_indent:
            metadata = re.fullmatch(r"[-*+]\s+([^:]+):\s*(.*)", line)
            if metadata and current_task == task:
                fields = {label.casefold(): field for label, field in FIELDS.items()}
                field = fields.get(metadata[1].casefold())
                if field:
                    task_fields.setdefault(current_task, []).append((field, metadata[2].strip(), number))
        elif line:
            current_task = None
            if branch and not seen_task and ":" in line:
                label, _, value = line.partition(":")
                if label in FIELDS:
                    branch[-1]["fields"].append((FIELDS[label], value.strip(), number))
    issues = []
    if len(selected) != 1:
        return {"levels": [], "items": [], "issues": ["Неоднозначный путь задачи"]}
    chosen, task_line = selected[0]
    if chosen and [x["level"] for x in chosen] != ["initiative", "epic", "task_group"]:
        issues.append(f"Неполный путь задачи в {path.relative_to(directory)}")
    levels = [{"level": node["level"], "id": node["id"], "source": node["source"]} for node in chosen]
    levels.append({"level": "task", "id": task, "source": f"{path.relative_to(root)}:{task_line}"})
    rows = []
    product = root / "docs/product-map.md"
    for number, line in _lines(product):
        label, sep, value = line.partition(":")
        if sep and label in PROJECT_FIELDS:
            rows.append(("project", PROJECT_FIELDS[label], value.strip(), f"docs/product-map.md:{number}"))
    for node in chosen:
        for field, value, number in node["fields"]:
            rows.append((node["level"], field, value, f"{path.relative_to(root)}:{number}"))
    for field, value, number in task_fields.get(task, []):
        rows.append(("task", field, value, f"{path.relative_to(root)}:{number}"))
    items = []
    by_value = {}
    per_level = set()
    for level, field, value, source in rows:
        key = (level, field)
        if key in per_level:
            issues.append(f"Повтор {field} на уровне {level}: {source}")
        per_level.add(key)
        if not value:
            issues.append(f"Пустое поле {field}: {source}")
            continue
        try:
            value, linked = _value(root, source, value)
        except (ValueError, OSError) as exc:
            issues.append(f"{source} — {exc}")
            continue
        key = (field, value)
        if key not in by_value:
            by_value[key] = {"field": field, "text": value, "levels": [], "sources": []}
            items.append(by_value[key])
        by_value[key]["levels"].append(level)
        by_value[key]["sources"].extend([source, *linked])
    for item in items:
        item["sources"] = list(dict.fromkeys(item["sources"]))
    # Distinct roles may point to the same section. Keep each role but send its
    # text once; references are zero-based indices within this response.
    owners = {}
    for index, item in enumerate(items):
        value = item["text"]
        if value in owners:
            item["text_ref"] = owners[value]
            del item["text"]
        else:
            owners[value] = index
    expected = {"project": ("outcome", "constraints")}
    expected.update({node["level"]: ("goal", "outcome", "constraints") for node in chosen if node["level"] != "task_group"})
    expected["task"] = ("goal", "outcome", "constraints")
    missing = {level: [field for field in fields if (level, field) not in per_level]
               for level, fields in expected.items()}
    missing = {level: fields for level, fields in missing.items() if fields}
    if not chosen:
        missing.update({"initiative": ["scope"], "epic": ["scope"]})
    return {"levels": levels, "items": items, "missing": missing,
            "confirmation": "unknown", "issues": issues}
