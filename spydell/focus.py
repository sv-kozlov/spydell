"""Goal hierarchy and execution order from the same OpenSpec task list."""

import re
from graphlib import TopologicalSorter
from pathlib import Path

from . import trace

HEADINGS = ("Инициатива", "Эпик", "Задача")
GOAL_PREFIXES = ("Project goal:", "Цель проекта:")
HEADER = re.compile(r"(#{2,4}) (Инициатива|Эпик|Задача) ([\w.-]+) — (.+)")
AREAS = re.compile(r"Области:\s*\[([^\]]+)\]")


def hierarchy(directory, tasks, graph, version, build, epic=None):
    """Keep legacy plans unchanged. Malformed declarations never select a branch."""
    path = directory / "tasks.md"
    if not path.is_file():
        return None
    lines = list(trace._lines(path))
    if not any(text.startswith(("Главный эпик:", "MVP:")) for _, text in lines):
        return None
    if graph["mode"] != "explicit" or graph["issues"]:
        raise ValueError("Для дерева нужны корректные прямые зависимости")
    at = {
        t["line"]: t["description"].split()[0]
        for t in tasks
        if Path(t["sourcePath"]) == path
    }
    parents, paths, nodes = [], {}, {}
    goal = main = None
    for line, text in lines:
        if line in at:
            if len(parents) != 3:
                raise ValueError(f"tasks.md:{line} — нет пути от инициативы до задачи")
            paths[at[line]] = list(parents)
        elif text.startswith(GOAL_PREFIXES):
            if goal is not None:
                raise ValueError("Повтор цели проекта")
            goal = text.partition(":")[2].strip()
        elif text.startswith("Главный эпик:"):
            if main is not None:
                raise ValueError("Повтор главного эпика")
            main = text.partition(":")[2].strip()
        elif match := HEADER.fullmatch(text):
            depth = len(match[1]) - 2
            key = match[3]
            if HEADINGS[depth] != match[2] or len(parents) < depth or key in nodes:
                raise ValueError(
                    f"tasks.md:{line} — проверьте уровень и уникальность {key}"
                )
            parents = parents[:depth] + [key]
            nodes[key] = {
                "title": match[4],
                "parent": parents[-2] if depth else None,
                "kind": match[2],
            }
        elif text.startswith("Приёмка:"):
            if len(parents) != 2 or "acceptance" in nodes[parents[1]]:
                raise ValueError(
                    f"tasks.md:{line} — укажите приёмку один раз под эпиком"
                )
            nodes[parents[1]]["acceptance"] = [
                s.strip() for s in text.partition(":")[2].split(",")
            ]
        elif text.startswith("MVP:"):
            if len(parents) != 2 or "target" in nodes[parents[1]]:
                raise ValueError(
                    f"tasks.md:{line} — укажите одну приёмку под заголовком эпика"
                )
            nodes[parents[1]]["target"] = text.partition(":")[2].strip()
        elif re.match(r"^#{1,4} ", text):
            parents = []
    if not goal or not main or nodes.get(main, {}).get("kind") != "Эпик":
        raise ValueError("Укажите цель проекта и главный эпик в tasks.md")
    if set(paths) != set(graph["dependencies"]):
        raise ValueError("Не все подзадачи связаны с деревом в tasks.md")
    for key, node in nodes.items():
        if node["kind"] == "Эпик" and key not in paths.get(node.get("target"), []):
            raise ValueError(f"Эпик {key} — укажите номер подзадачи MVP в этом эпике")
        if node["kind"] == "Эпик":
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
        if nodes.get(epic, {}).get("kind") != "Эпик":
            raise ValueError(f"Нет эпика {epic} в tasks.md")
        main = epic
    target = nodes[main]["target"]
    # Longest remaining dependency path first. A shared prerequisite can belong
    # to another epic. Its priority follows the outcome that it unlocks.
    phase = "mvp"
    roots = [target]
    checks, proof_issues = task_checks(directory, target)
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
            proof_issues.extend(trace.results(directory, version, checks, build)[2])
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


def task_checks(directory, number):
    proof_issues = []
    matrix = directory / "acceptance/spec-matrix.md"
    checks = {}
    if matrix.is_file():
        for _, row in trace._rows(matrix, proof_issues):
            ids = row.get("задачи", row.get("tasks", "")).split(",")
            if number in [n.strip() for n in ids]:
                keys, mixed = trace.check_ids(trace.test_name(row))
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
    matches = AREAS.findall(text)
    if len(matches) != 1 or text.count("Области:") != 1:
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
