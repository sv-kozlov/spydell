"""Recognize the execution assessment without interpreting its quoted prose."""

import json
import re

FIELD = re.compile(
    r"(?:^|(?<=[.!?])\s+|\b(?=Зависит\s+от\s+(?:\d|—)))Зависит\s+от\b", re.IGNORECASE
)
_BASIS = re.compile(
    r"\bExecution[ \t]*:[ \t]*[^;\s][^;\n]*;[ \t]*"
    r"Parallel[ \t]*:[ \t]*[^;\s][^;\n]*;[ \t]*Basis[ \t]*:[ \t]*",
    re.IGNORECASE,
)
_BASIS_CONTROL = re.compile(
    r"\b(?:blocked-by|allowed-paths|repository|Области)[ \t]*:"
    r"|\[(?:profiles|профили|required-skills|обязательные-навыки)\b",
    re.IGNORECASE,
)


def has_assessment(text):
    return _BASIS.search(text) is not None


def graph_description(text):
    """Hide a quoted Basis, but never silently guess about an unquoted marker."""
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
            if _BASIS_CONTROL.search(basis):
                errors.append("управляющее поле внутри Basis: перенесите его за кавычки")
            tail = text[end:].lstrip(" \t")
            if tail and tail[0] not in ".;!?\n":
                return text, ["после строки Basis нужен разделитель"]
            # Keep offsets stable for resource editors that splice the original text.
            parts.append('"' + ' ' * (end - value - 2) + '"')
            position = end
            continue
        end = text.find("\n", value)
        end = len(text) if end < 0 else end
        markers = []
        for field in FIELD.finditer(text, value, end):
            keyword = re.search(r"Зависит", field.group(), re.IGNORECASE)
            markers.append(field.start() + keyword.start())
        markers.extend(control.start() for control in _BASIS_CONTROL.finditer(text, value, end))
        if markers:
            before = text[value:min(markers)].rstrip()
            if not before or before[-1] not in ".;!?":
                errors.append("неоднозначное поле в Basis: заключите основание в кавычки")
        parts.append(text[value:end])
        position = end
    parts.append(text[position:])
    return "".join(parts), errors
