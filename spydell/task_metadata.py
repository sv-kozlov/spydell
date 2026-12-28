"""Canonical task fields and the read adapter for legacy plans."""

import json
import re

# Keep the original offsets for editors. The two dependency labels have equal
# width. Move the extra space in the legacy empty value before "none".
_LEGACY_DEP = re.compile(r"\bЗависит(\s+)от\b(?:(\s+)—(\s+)нет\b)?", re.I)
_LEGACY_CONTROL = re.compile(r"\bОбласти(?=[ \t]*:)|\[(?:профили|обязательные-навыки)\b", re.I)
_ALIASES = {"области": "Areas", "[профили": "[profiles", "[обязательные-навыки": "[required-skills"}
_BLOCKED_BY = re.compile(r"\bblocked-by:[^;)\n]*", re.I)
_LEGACY_BLOCKER = re.compile(
    r"((?:^blocked-by:|,)[ \t]*`?)(нет(?=`?[ \t]*(?:,|$))|архив(?= [\w.-]+`?[ \t]*(?:,|$)))",
    re.I,
)


def _dependency_label(match):
    empty = match[2] + match[3] + "none" if match[2] else ""
    return "Depends" + match[1] + "on" + empty


def blockers(text):
    """Translate only complete blocker values, never prose outside the field."""
    def value(match):
        return match[1] + ("none" if match[2].casefold() == "нет" else "archive")

    return _BLOCKED_BY.sub(lambda m: _LEGACY_BLOCKER.sub(value, m[0]), text)


def controls(text):
    return _LEGACY_CONTROL.sub(lambda m: _ALIASES[m[0].casefold()], blockers(text))


NUMBER = r"[0-9]+(?:\.[0-9]+)*"
LABEL = re.compile(r"\bDepends\s+on\b", re.I)
_FIELD = re.compile(
    r"(?:^|(?<=[.!?;\]])\s+|\b(?=Depends\s+on\s+(?:\d|—|none\b)))(Depends\s+on\b)", re.I
)
_VALUE = re.compile(
    rf"\s+(?:none|({NUMBER}(?:\s*,\s*{NUMBER})*))(?=\.(?:\s|$)|\r?$)", re.I
)
_BASIS = re.compile(
    r"\bExecution[ \t]*:[ \t]*[^;\s][^;\n]*;[ \t]*"
    r"Parallel[ \t]*:[ \t]*[^;\s][^;\n]*;[ \t]*Basis[ \t]*:[ \t]*",
    re.IGNORECASE,
)
_BASIS_CONTROL = re.compile(
    r"\b(?:blocked-by|allowed-paths|repository|Areas)[ \t]*:"
    r"|\[(?:profiles|required-skills)\b", re.I,
)


def has_assessment(text):
    return _BASIS.search(text) is not None


def dependency_hint(description):
    """Distinguish free prose in an unquoted Basis from an explicit task field."""
    label = LABEL.search(description)
    if not label:
        return None
    assessment = _BASIS.search(description)
    if assessment and assessment.end() <= label.start():
        reason = description[assessment.end():]
        offset = label.start() - assessment.end()
        if (not reason.startswith('"') and not _BASIS_CONTROL.search(controls(reason[:offset]))
                and not _VALUE.match(description, label.end())):
            return ('Текст Basis заключите в двойные кавычки JSON, например Basis: "проверка зависит от доступа". '
                    'Зависимости задачи укажите в dependencies.')
    return 'Укажите зависимости в dependencies'


def graph_description(text):
    """Mask quoted rationale and adapt legacy dependencies without shifting spans."""
    parts, errors = [], []
    position = 0
    while match := _BASIS.search(text, position):
        value = match.end()
        parts.append(text[position:value])
        if value < len(text) and text[value] == '"':
            try:
                basis, end = json.JSONDecoder().raw_decode(text, value)
            except json.JSONDecodeError:
                return text, ["неверная или незакрытая строка Basis"]
            if _BASIS_CONTROL.search(controls(basis)):
                errors.append("управляющее поле внутри Basis: перенесите его за кавычки")
            tail = text[end:].lstrip(" \t")
            if tail and tail[0] not in ".;!?\n":
                return text, ["после строки Basis нужен разделитель"]
            parts.append('"' + ' ' * (end - value - 2) + '"')
            position = end
            continue
        end = text.find("\n", value)
        end = len(text) if end < 0 else end
        basis = controls(_LEGACY_DEP.sub(_dependency_label, text[value:end]))
        markers = [m.start(1) for m in _FIELD.finditer(basis)]
        markers.extend(control.start() for control in _BASIS_CONTROL.finditer(basis))
        if markers:
            before = basis[:min(markers)].rstrip()
            if not before or before[-1] not in ".;!?":
                errors.append("неоднозначное поле в Basis: заключите основание в кавычки")
        parts.append(text[value:end])
        position = end
    parts.append(text[position:])
    return _LEGACY_DEP.sub(_dependency_label, "".join(parts)), errors


def dependencies(description):
    """Read graph_description output. None denotes a malformed explicit field."""
    fields = []
    for field in _FIELD.finditer(description):
        value = _VALUE.match(description, field.end())
        if value:
            parents = [n.strip() for n in value[1].split(",")] if value[1] else []
            fields.append((field.start(1), value.end(), parents))
        else:
            fields.append((field.start(1), field.end(), None))
    return fields


def dependency_text(parents):
    return "Depends on " + (", ".join(parents) if parents else "none")


def task_text(text):
    """Render a new draft without rewriting quoted examples or ordinary prose."""
    description, errors = graph_description(text)
    if errors:
        raise ValueError("; ".join(errors))
    for start, end, parents in reversed(dependencies(description)):
        if parents is None:
            raise ValueError("Проверьте поле Depends on")
        text = text[:start] + dependency_text(parents) + text[end:]
    return controls(text)
