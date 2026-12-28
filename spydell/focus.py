"""Goal hierarchy and execution order from the same OpenSpec task list."""

import re
from graphlib import TopologicalSorter
from pathlib import Path

from . import trace
from .task_metadata import controls, graph_description

HEADINGS = ("Initiative", "Epic", "Task")
GOAL_PREFIX = "Project goal:"
HEADER = re.compile(r"(#{2,4}) (Initiative|Epic|Task) ([\w.-]+) — (.+)")
AREA_LABEL = re.compile(r"\bAreas[ \t]*:", re.I)
AREAS = re.compile(AREA_LABEL.pattern + r"\s*\[([^\]]+)\]", re.I)
_LEGACY_PREFIXES = {
    "Цель проекта:": GOAL_PREFIX,
    "Главный эпик:": "Main epic:",
    "Приёмка:": "Acceptance:",
    "Пауза:": "Pause:",
    "Требует архив:": "Requires archive:",
}
_LEGACY_HEADINGS = dict(zip(("Инициатива", "Эпик", "Задача"), HEADINGS))
_LEGACY_HEADER = re.compile(r"^(#{2,4} )(Инициатива|Эпик|Задача) ")


def plan_line(text):
    """Adapt only the structural prefix. Preserve titles, IDs and prose."""
    if text.startswith("#"):
        return _LEGACY_HEADER.sub(lambda m: m[1] + _LEGACY_HEADINGS[m[2]] + " ", text)
    for old, new in _LEGACY_PREFIXES.items():
        if text.startswith(old):
            return new + text[len(old):]
    return text


def hierarchy(directory, tasks, graph, version, build, epic=None, *, index=None):
    """Keep legacy plans unchanged. Malformed declarations never select a branch."""
    sources = sorted({Path(t['sourcePath']) for t in tasks})
    if directory.parent.name == 'changes' and directory.parent.parent.name == 'openspec':
        from .task_files import files as task_files
        sources = sorted(set(sources) | set(task_files(directory.parents[2], directory.name)))
    if not sources or any(not p.is_file() or not p.is_relative_to(directory) for p in sources):
        return None
    lines = [(path, number, plan_line(text)) for path in sources for number, text in trace._lines(path)]
    if not any(text.startswith(("Main epic:", "MVP:")) for _, _, text in lines):
        return None
    if graph["mode"] != "explicit" or graph["issues"]:
        raise ValueError("Для дерева нужны корректные прямые зависимости")
    at = {
        (Path(t["sourcePath"]), t["line"]): t["description"].split()[0]
        for t in tasks
    }
    parents, paths, nodes = [], {}, {}
    goal = main = None
    current_source = None
    for source, line, text in lines:
        if source != current_source:
            parents = []
            current_source = source
            local = set()
        if (source, line) in at:
            if len(parents) != 3:
                raise ValueError(f"tasks.md:{line} — нет пути от инициативы до задачи")
            paths[at[source, line]] = list(parents)
        elif text.startswith(GOAL_PREFIX):
            value = text.partition(":")[2].strip()
            if 'goal' in local or (goal is not None and goal != value):
                raise ValueError("Повтор цели проекта")
            local.add('goal')
            goal = value
        elif text.startswith("Main epic:"):
            value = text.partition(":")[2].strip()
            if 'main' in local or (main is not None and main != value):
                raise ValueError("Повтор главного эпика")
            local.add('main')
            main = value
        elif match := HEADER.fullmatch(text):
            depth = len(match[1]) - 2
            key = match[3]
            if HEADINGS[depth] != match[2] or len(parents) < depth or ('node', key) in local:
                raise ValueError(
                    f"tasks.md:{line} — проверьте уровень и уникальность {key}"
                )
            parents = parents[:depth] + [key]
            item = {"title": match[4], "parent": parents[-2] if depth else None, "kind": match[2]}
            local.add(('node', key))
            if key in nodes and any(nodes[key][field] != item[field] for field in item):
                raise ValueError(f"{source.name}:{line} — противоречивый узел {key}")
            nodes.setdefault(key, item)
        elif text.startswith("Acceptance:"):
            value = [s.strip() for s in text.partition(":")[2].split(",")]
            if len(parents) != 2 or ('acceptance', parents[1]) in local or ("acceptance" in nodes[parents[1]] and nodes[parents[1]]["acceptance"] != value):
                raise ValueError(
                    f"tasks.md:{line} — укажите приёмку один раз под эпиком"
                )
            nodes[parents[1]]["acceptance"] = value
            local.add(('acceptance', parents[1]))
        elif text.startswith("MVP:"):
            value = text.partition(":")[2].strip()
            if len(parents) != 2 or ('target', parents[1]) in local or ("target" in nodes[parents[1]] and nodes[parents[1]]["target"] != value):
                raise ValueError(
                    f"tasks.md:{line} — укажите одну приёмку под заголовком эпика"
                )
            nodes[parents[1]]["target"] = value
            local.add(('target', parents[1]))
        elif re.match(r"^#{1,4} ", text):
            parents = []
    if not goal or not main or nodes.get(main, {}).get("kind") != "Epic":
        raise ValueError("Укажите цель проекта и главный эпик в tasks.md")
    if set(paths) != set(graph["dependencies"]):
        raise ValueError("Не все подзадачи связаны с деревом в tasks.md")
    for key, node in nodes.items():
        if node["kind"] == "Epic" and key not in paths.get(node.get("target"), []):
            raise ValueError(f"Эпик {key} — укажите номер подзадачи MVP в этом эпике")
        if node["kind"] == "Epic":
            required = node.setdefault(
                "acceptance",
                [
                    n
                    for n, path in paths.items()
                    if path[1] == key
                    and n != node["target"]
                    and re.match(
                        r"^(?:\d+\. )?Integrated Wave Acceptance\b",
                        nodes[path[2]]["title"],
                    )
                ],
            )
            if len(set(required)) != len(required) or any(
                n == node["target"] or key not in paths.get(n, []) for n in required
            ):
                raise ValueError(f"Эпик {key} — проверьте номера обязательной приёмки")
    if epic is not None:
        if nodes.get(epic, {}).get("kind") != "Epic":
            raise ValueError(f"Нет эпика {epic} в tasks.md")
        main = epic
    target = nodes[main]["target"]
    # Longest remaining dependency path first. A shared prerequisite can belong
    # to another epic. Its priority follows the outcome that it unlocks.
    phase = "mvp"
    roots = [target]
    index = index or trace.Trace(directory)
    checks, proof_issues = task_checks(directory, target, index=index)
    acceptance = [n for n in nodes[main]["acceptance"] if n not in graph["done"]]
    if not checks or proof_issues:
        raise ValueError(
            f"Уточните связь MVP {target} с проверкой в acceptance/spec-matrix.md"
        )
    if target in graph["done"]:
        phase = "verify_mvp"
        if not build:
            proof_issues.append("Укажите сборку MVP через --build")
        else:
            proof_issues.extend(trace.results(directory, version, checks, build, index=index)[2])
        if not proof_issues:
            phase = "acceptance" if acceptance else "extensions"
            roots = acceptance or [
                key for key, path in paths.items() if path[1] == main
            ]
    depth = dict.fromkeys(roots, 0)
    deps = graph["dependencies"]
    for child in reversed(list(TopologicalSorter(deps).static_order())):
        if child in depth:
            for parent in deps[child]:
                depth[parent] = max(depth.get(parent, 0), depth[child] + 1)
    return {
        "goal": goal,
        "acceptance": acceptance,
        "main": main,
        "target": target,
        "nodes": nodes,
        "paths": paths,
        "depth": depth,
        "checks": list(checks),
        "scenario": next(
            t["description"] for t in tasks if t["description"].split()[0] == target
        ),
        "phase": phase,
        "proof_issues": proof_issues,
    }


def task_checks(directory, number, *, index=None):
    proof_issues = []
    index = index or trace.Trace(directory)
    checks = {}
    for _, row in index.rows(proof_issues):
        ids = row.get("tasks", "").split(",")
        if number in [n.strip() for n in ids]:
            keys, mixed = index.checks(trace.test_name(row))
            checks.update(keys)
            proof_issues.extend(mixed)
    return checks, proof_issues


def branch(tree, task=None):
    nodes = tree["nodes"]
    main = nodes[tree["main"]]
    result = {
        "phase": tree["phase"],
        "acceptance": tree["acceptance"],
        "proof_issues": tree["proof_issues"],
        "goal": tree["goal"],
        "initiative": nodes[main["parent"]]["title"],
        "epic": tree["main"],
        "outcome": main["title"],
        "target": tree["target"],
        "scenario": tree["scenario"],
        "checks": tree["checks"],
    }
    if task in tree["paths"]:
        result["path"] = [
            {"id": key, "title": nodes[key]["title"]} for key in tree["paths"][task]
        ]
        result["required"] = task in tree["depth"]
    return result


def areas(text):
    description, errors = graph_description(text)
    text = controls(description)
    matches = AREAS.findall(text)
    if errors or len(matches) != 1 or len(AREA_LABEL.findall(text)) != 1:
        return None
    values = {s.strip().casefold().rstrip("/") for s in matches[0].split(",")}
    if any(
        not re.fullmatch(r"[\w.:-]+(?:/[\w.:-]+)*", v)
        or set(v.split("/")) & {".", ".."}
        for v in values
    ):
        return None
    return values


def batch(tasks, candidates):
    """One deterministic set of nonoverlapping declared write scopes."""
    return select_batch(
        {t["description"].split()[0]: t["description"] for t in tasks}, candidates
    )


def overlaps(a, b):
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def select_batch(descriptions, candidates):
    selected, occupied, waiting = [], {}, {}
    for task in candidates:
        scope = areas(descriptions[task])
        if selected and (not scope or not occupied):
            waiting[task] = "Не подтверждены области совместной записи"
            continue
        overlap = next(
            (
                k
                for k, prior in occupied.items()
                if any(overlaps(a, b) for a in scope for b in prior)
            ),
            None,
        )
        if overlap:
            waiting[task] = f"Общая область с {overlap}"
            continue
        selected.append(task)
        if scope:
            occupied[task] = scope
    return selected, waiting
