"""Reconstruct the task graph from one complete OpenSpec apply snapshot."""

import re
from graphlib import CycleError, TopologicalSorter

from . import constraints
from .task_metadata import FIELD as _FIELD, graph_description

_NUMBER = r"[0-9]+(?:\.[0-9]+)*"
_START = re.compile(rf"({_NUMBER})(?=\s|$)")
_VALUE = re.compile(
    rf"\s+(?:—\s+нет|({_NUMBER}(?:\s*,\s*{_NUMBER})*))(?=\.(?:\s|$)|$)",
    re.IGNORECASE,
)


def analyze(
    tasks: list[dict], proposed: str | None = None, *, directory=None, headers=None
) -> dict:
    """Return structural readiness only. A proposed mark never changes the snapshot."""
    descriptions = [graph_description(t["description"]) for t in tasks]
    explicit = any(_FIELD.search(text) for text, _ in descriptions)
    locations = {}
    dependencies = {}
    done = set()
    issues = []
    unnumbered = 0
    unconfirmed = []
    groups = constraints.group_headers(directory, tasks) if headers is None else headers
    local = {}
    for task, (description, basis_errors) in zip(tasks, descriptions):
        text = description.strip()
        place = f"{task['sourcePath']}:{task['line']}"
        issues.extend(f"{place}: {error}" for error in basis_errors)
        match = _START.match(text)
        if not match:
            unnumbered += 1
            issues.append(f"{place}: нет номера задачи в начале описания")
            continue
        number = match[1]
        if number in locations:
            issues.append(f"Повтор номера {number}: {locations[number]} и {place}")
            continue
        locations[number] = place
        if task["done"]:
            done.add(number)

        parents = []
        if explicit:
            fields = _FIELD.split(text)
            value = _VALUE.match(fields[1]) if len(fields) == 2 else None
            if not value:
                issues.append(
                    f"{number} ({place}): отсутствует или неверно поле «Зависит от»"
                )
            elif value[1]:
                parents = [part.strip() for part in value[1].split(",")]
                if len(set(parents)) != len(parents):
                    issues.append(
                        f"{number} ({place}): повтор предшественника {value[1]}"
                    )
        elif not task["done"] and not any(
            re.search(r"\bblocked-by:", line, re.IGNORECASE)
            for line in constraints.annotations(groups, number, task)
        ):
            unconfirmed.append(number)
        dependencies[number] = parents
        local[number] = [
            v
            for v in constraints.fields(groups, number, task)
            if re.fullmatch(_NUMBER, v)
        ]

    # Resolve forward references after reading all numbers. File order is not an edge.
    for number, values in local.items():
        parents = dependencies[number]
        for value in values:
            targets = [value]
            if "." not in value and value not in locations:
                targets = [n for n in locations if n.startswith(value + ".")] or [value]
            for target in targets:
                if target not in parents:
                    parents.append(target)

    def label(number):
        return f"{number} ({locations[number]})"

    try:
        TopologicalSorter(dependencies).prepare()
    except CycleError as exc:
        # graphlib reports predecessor -> consumer. Show "depends on" instead.
        issues.append("Цикл: " + " → ".join(map(label, reversed(exc.args[1]))))

    if proposed is not None:
        if proposed not in locations:
            issues.append(f"Нет задачи {proposed} для отметки")
        elif proposed in done:
            issues.append(f"{label(proposed)} уже отмечена")

    ready = []
    blocked = {}
    for number, parents in dependencies.items():
        waiting = []
        for parent in parents:
            if parent not in locations:
                issues.append(f"{label(number)}: нет предшественника {parent}")
            elif parent not in done:
                waiting.append(parent)
                if number in done or number == proposed:
                    issues.append(
                        f"{label(number)}: преждевременная отметка, не завершена {label(parent)}"
                    )
        if number not in done:
            if waiting:
                blocked[number] = waiting
            else:
                ready.append(number)
    return {
        "mode": "explicit" if explicit else "legacy",
        # A stray checkbox still invalidates readiness. The named edges can
        # only be used to explain dependencies if no other graph error exists.
        "numbered_valid": len(issues) == unnumbered,
        "ready": [] if issues else ready,
        "unconfirmed": unconfirmed,
        "dependencies": dependencies,
        "blocked": blocked,
        "issues": issues,
        "done": [number for number in dependencies if number in done],
    }
