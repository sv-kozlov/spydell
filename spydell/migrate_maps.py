"""Translate only the machine-readable parts of an initiative map or roadmap."""

from pathlib import Path
import re

from . import focus, trace
from .links import with_anchor

if (Path(__file__).parent / "doc_checks.py").is_file():
    from . import doc_checks as check
else:
    from skills.spydell.scripts import check


PRODUCT = {"## Источники": "## Sources", "## Цель и ограничения": "## Goal and constraints"}
MAP = set(check.SECTION_ALIASES.values()) - {"slices"} - {s.casefold() for s in check.ACCEPTANCE_SECTIONS}
SLICE_FIELDS = {"wave", "state", "predecessors", "repository", "execution", "parallel with", "change"}
VALUES = {
    "predecessors": {"none"}, "parallel with": {"none"}, "execution": {"none"},
    "type": {"action"}, "status": {"answered", "closed", "owner decision"},
}
TABLES = {
    "slices": SLICE_FIELDS | {"id", "slice"},
    "accepted decisions": {"code", "decision", "source"},
    "accepted simplifications": {"code", "simplification", "limit", "when to reconsider"},
    "open frontier": {"code", "question", "type", "status", "impact", "owner", "next step"},
    "sessions": {"session", "role", "slice", "repository and branch", "lead", "state"},
    "team": {"name", "role", "model class"},
}
# Template labels that do not participate in check.py validation.
EXTRA = {
    "решение": "decision", "источник": "source", "вопрос": "question", "на что влияет": "impact",
    "что упрощено": "simplification", "предел": "limit", "условие пересмотра": "when to reconsider",
    "сессия": "session", "роль": "role", "репозиторий и ветка": "repository and branch",
    "ведущий": "lead", "имя": "name", "класс модели": "model class",
}
SEPARATOR = re.compile(r"\|(?:[ \t]*:?-+:?[ \t]*\|)+[ \t]*$")
NEXT = re.compile(r"\bСледующий свободный номер(?=\s*[—:-]\s*\d+)", re.I)


def _value(field, raw):
    value = raw.strip(" \t\r\n`")
    if not value:
        return raw
    english = check.field_value(value)
    if field == "execution" and (parts := re.fullmatch(r"\w+(\s*/\s*)\w+", value)):
        model, effort = check.execution_parts(value)
        if model not in check.CLASSES or effort not in check.EFFORTS:
            raise ValueError(f"Unknown execution class or effort: {value}")
        english = model + parts[1] + effort
    elif field == "model class":
        english = check.CLASS_ALIASES.get(value.casefold(), value)
    elif field == "state" and value.isalpha():
        from .dashboard_data import planned_status
        state = planned_status(value)
        english = state if state in {"accepted", "implemented", "dropped"} else value
    elif english not in VALUES.get(field, ()):
        return raw
    return raw.replace(value, english, 1)


def _table_header(cells, allowed):
    fields = []
    for i, cell in enumerate(cells):
        label = cell.strip()
        key = check.field_name(label)
        key = EXTRA.get(key, key)
        if key not in allowed:
            fields.append(None)
            continue
        if key in fields:
            raise ValueError(f"Duplicate column: {key}")
        fields.append(key)
        if label.casefold() != key:
            cells[i] = cell.replace(label, key.capitalize(), 1)
    return fields


def _question(line):
    field = re.match(r"^(\*\*)(Статус|Status)(:\*\*[ \t]*)([^.,;!\r\n]+)", line, re.I)
    if not field:
        return line
    body = line[field.start(4):]
    prepared = "подготовлен к показу; ответ не подтверждён."
    if body.startswith(prepared):
        body = "prepared. The answer is unconfirmed." + body[len(prepared):]
    else:
        body = _value("status", field[4]) + line[field.end(4):]
    return field[1] + "Status" + field[3] + body


def translate(name: str, text: str) -> str:
    """Preserve each untouched byte, including the original line ending."""
    filename = Path(name).name
    product = name == "docs/product-map.md"
    if not product and (filename not in {"map.md", "roadmap.md"} or "archive" in Path(name).parts):
        return text
    roadmap = filename == "roadmap.md"
    lines = text.splitlines(keepends=True)
    visible = dict(trace.acceptance_lines(text))
    sections, labels, cards, slices = set(), set(), set(), set()
    section = None
    card = False
    columns = None
    for index, raw in enumerate(lines):
        line = visible.get(index + 1, "")
        if not line or line != raw.strip():
            columns = None
            continue
        if product:
            if line in PRODUCT and raw.startswith(line):
                lines[index] = with_anchor(raw, PRODUCT[line] + raw[len(line):], text)
            elif focus.plan_line(raw).startswith(focus.GOAL_PREFIX):
                lines[index] = focus.plan_line(raw)
            continue
        title = check.HEADING.match(raw)
        if title:
            columns = None
            labels.clear()
            if title[1] == "###":
                if roadmap:
                    card = section in (None, "slices") and re.match(r"\S+\s+[—–-]\s+", title[2])
                else:
                    card = check.VALID_CODE.fullmatch(title[2])
                if card:
                    ident = title[2].split()[0]
                    if ident in cards:
                        raise ValueError(f"Duplicate card: {ident}")
                    cards.add(ident)
                continue
            card = False
            label = title[2].casefold()
            # A qualified title such as “Решения владельца при приёмке A1” is prose.
            section = check.section_name(label) if label in check.SECTION_ALIASES else label
            if section not in ({"slices"} if roadmap else MAP):
                section = ""
                continue
            section = {"open questions": "open frontier", "decisions": "accepted decisions"}.get(section, section)
            if section in sections:
                raise ValueError(f"Duplicate section: {section}")
            sections.add(section)
            if label in check.SECTION_ALIASES:
                replacement = raw[:title.start(2)] + section.capitalize() + raw[title.end(2):]
                lines[index] = with_anchor(raw, replacement, text)
            continue
        if section in TABLES and line.startswith("|"):
            if SEPARATOR.fullmatch(line):
                continue
            cells = re.split(r"(?<!\\)\|", raw)
            end = -1 if line.endswith("|") else len(cells)
            data = cells[1:end]
            if SEPARATOR.fullmatch(visible.get(index + 2, "")):
                if roadmap and not any(check.field_name(cell) == "id" for cell in data):
                    columns = None
                    continue
                columns = _table_header(data, TABLES[section])
            elif columns and any(columns):
                if len(data) != len(columns):
                    raise ValueError(f"Inconsistent column count at line {index + 1}")
                if roadmap:
                    ident = data[columns.index("id")].strip(" `\t\r\n")
                    if not ident or ident in slices:
                        raise ValueError(f"Missing or duplicate slice ID at line {index + 1}")
                    slices.add(ident)
                data = [_value(key, cell) for key, cell in zip(columns, data)]
            cells[1:end] = data
            lines[index] = "|".join(cells)
            continue
        columns = None
        if not roadmap:
            if card:
                if re.match(r"^\*\*(Статус|Status):\*\*", raw, re.I):
                    if "status" in labels:
                        raise ValueError(f"Duplicate question status at line {index + 1}")
                    labels.add("status")
                lines[index] = _question(raw)
            elif (section == "open frontier" and "`" not in raw and "[" not in raw
                  and re.search(r"(?:^|[.!?]\s+)Следующий свободный номер\s*[—:-]\s*\d+\.?\s*$", line, re.I)):
                lines[index] = NEXT.sub("Next available number", raw)
        elif card and (field := check.FIELD.match(raw)):
            key = check.field_name(field[1])
            if key not in SLICE_FIELDS:
                continue
            if key in labels:
                raise ValueError(f"Duplicate slice field: {key}")
            labels.add(key)
            label = "Predecessor" if key == "predecessors" else key.capitalize()
            if field[1].isascii():
                label = field[1]
            lines[index] = (raw[:field.start(1)] + label + raw[field.end(1):field.start(2)]
                            + _value(key, raw[field.start(2):]))
    return "".join(lines)
