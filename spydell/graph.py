"""Reconstruct the task graph from one complete OpenSpec apply snapshot."""

import re
from graphlib import CycleError, TopologicalSorter

_NUMBER = r"[0-9]+(?:\.[0-9]+)*"
_START = re.compile(rf"({_NUMBER})(?=\s|$)")
_FIELD = re.compile(
    r"(?:^|(?<=[.!?])\s+|\b(?=Зависит\s+от\s+(?:\d|—)))Зависит\s+от\b", re.IGNORECASE
)
_VALUE = re.compile(
    rf"\s+(?:—\s+нет|({_NUMBER}(?:\s*,\s*{_NUMBER})*))(?=\.(?:\s|$)|$)",
    re.IGNORECASE,
)


def analyze(tasks: list[dict], proposed: str | None = None) -> dict:
    """Return structural readiness only. A proposed mark never changes the snapshot."""
    explicit = any(_FIELD.search(t["description"]) for t in tasks)
    locations = {}
    dependencies = {}
    done = set()
    issues = []
    previous = None
    for task in tasks:
        text = task["description"].strip()
        place = f"{task['sourcePath']}:{task['line']}"
        match = _START.match(text)
        if not match:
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
        elif not task["done"]:
            # Keep completed legacy marks, even out of order. An intervening
            # checkmark must not let us jump over earlier unfinished work.
            if previous:
                parents.append(previous)
            previous = number
        elif previous is None or previous in done:
            previous = number
        dependencies[number] = parents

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
        "ready": [] if issues else ready,
        "dependencies": dependencies,
        "blocked": blocked,
        "issues": issues,
        "done": [number for number in dependencies if number in done],
    }
