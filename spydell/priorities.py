"""One project queue over the active OpenSpec changes, without another task list."""

import re
from graphlib import CycleError, TopologicalSorter

from . import trace
from .actions import next_step, pending_artifacts
from .compat import skill_issue
from .execution import checkpoint
from .focus import select_batch
from .graph import analyze
from .readiness import assess
from .state import StateError, identifier, stamp

LEAD_STEPS = {"spec", "tasks", "review", "verify"}


def configured(project):
    path = project.planning / "openspec/priorities.md"
    if (
        path.is_symlink()
        or path.exists()
        and (path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1)
    ):
        raise StateError("Нужен обычный файл openspec/priorities.md")
    return path.is_file()


def priorities(path):
    goals = [
        s.partition(":")[2].strip()
        for _, s in trace._lines(path)
        if s.startswith("Цель проекта:")
    ]
    if len(goals) != 1 or not goals[0]:
        raise StateError("Укажите одну цель проекта в priorities.md")
    issues, plan, ranks = [], {}, {}
    for location, row in trace._rows(path, issues, keys=("эпик",)):
        if set(row) != {"инициатива", "эпик", "приоритет", "требует mvp"}:
            raise StateError(f"{location} — проверьте заголовки таблицы приоритетов")
        key, initiative = row["эпик"], row["инициатива"]
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", key) or key in plan:
            raise StateError(f"{location} — неверный или повторный эпик {key}")
        change, epic = key.split("/")
        identifier(change)
        if not re.fullmatch(r"[1-9]\d*\.[1-9]\d*", row["приоритет"]):
            raise StateError(f"{location} — нужен приоритет вида 1.2")
        rank = list(map(int, row["приоритет"].split(".")))
        if ranks.setdefault(initiative, rank[0]) != rank[0]:
            raise StateError(f"{location} — разные приоритеты инициативы {initiative}")
        needs = row["требует mvp"]
        requires = [] if needs == "—" else [s.strip() for s in needs.split(",")]
        plan[key] = {
            "change": change,
            "epic": epic,
            "initiative_id": initiative,
            "priority": rank,
            "requires": requires,
        }
    if issues or not plan:
        raise StateError(
            issues[0] if issues else "Нет таблицы приоритетов в priorities.md"
        )
    for key, item in plan.items():
        for dep in item["requires"]:
            if dep not in plan:
                raise StateError(f"{key} — нет приоритета требуемого эпика {dep}")
    return goals[0], plan


def schedule(project, build):
    project.context()
    listing = project._json("list").get("changes")
    if not isinstance(listing, list) or not all(
        isinstance(x, dict) and isinstance(x.get("name"), str) for x in listing
    ):
        raise StateError("Нет списка пакетов OpenSpec")
    names = sorted(identifier(x["name"]) for x in listing)
    result = {
        "operation": "next",
        "scope": "project",
        "build": build,
        "authorized": False,
        "batch": [],
        "candidates": [],
        "waiting": {},
        "issues": [],
        "unranked": names,
    }
    states = {}
    if not configured(project):
        return dict(
            result,
            step="focus",
            next="Укажите цель и активные эпики в openspec/priorities.md.",
        ), states
    path = project.planning / "openspec/priorities.md"
    original = path.read_bytes()
    goal, plan = priorities(path)
    changes = {v["change"] for v in plan.values()}
    result.update(goal=goal, unranked=sorted(set(names) - changes))
    before = {}
    for change in sorted(changes):
        if change not in names:
            raise StateError(f"Нет активного пакета {change} из priorities.md")
        directory = project.planning / "openspec/changes" / change
        if directory.resolve() != directory:
            raise StateError(f"Неоднозначный каталог {change}")
        before[change] = stamp(directory)
        states[change] = project.read(change)
    _order(result, plan, states)
    if (
        not configured(project)
        or original != path.read_bytes()
        or any(stamp(s.directory) != before[k] for k, s in states.items())
    ):
        raise StateError("При выборе шага проекта изменились приоритеты или пакеты")
    return result, states


def _graph(result, plan, states):
    # Task nodes use change:number. Milestones use change/epic and require proof.
    edges, descriptions, owners, ready, proven = {}, {}, {}, {}, set()
    titles, paths = {}, {}
    preparing = {
        name: next_step(state, result["build"])
        for name, state in states.items()
        if pending_artifacts(state)
    }
    for key, item in plan.items():
        change, epic = item["change"], item["epic"]
        state = states[change]
        if change in preparing:
            # No trustworthy task graph yet. Keep the milestone and its incoming
            # edges so that independent packages and preparation can still run.
            draft = preparing[change]
            item.update(
                {
                    k: draft[k]
                    for k in ("step", "next", "artifact", "issues", "revision")
                }
            )
            edges[key] = item["requires"]
            ready[key] = set()
            continue
        gate = assess(state, epic=epic, include_tree=True, build=result["build"])
        if "tree" not in gate:
            raise StateError(f"{key} — " + (gate["issues"] or ["нет дерева задач"])[0])
        tree, focus = gate["tree"], gate["focus"]
        initiative = tree["nodes"][epic]["parent"]
        if (
            focus["goal"] != result["goal"]
            or initiative != item["initiative_id"]
            or titles.setdefault(initiative, focus["initiative"]) != focus["initiative"]
        ):
            raise StateError(
                f"{key} — сверьте цель и инициативу с priorities.md и остальными пакетами"
            )
        paths[change] = tree["paths"]
        target = f"{change}:{focus['target']}"
        edges[key] = [target]
        item.update(
            focus=focus,
            revision=gate["revision"],
            issues=gate["issues"],
            blockers=gate["blockers"],
        )
        ready[key] = {f"{change}:{n}" for n in gate["candidates"]}
        if (
            not gate["issues"]
            and focus["target"] not in gate["blockers"]
            and focus["phase"] == "extensions"
        ):
            proven.add(key)
        if gate["issues"]:
            item["step"] = (
                "review" if gate["issues"] == [gate.get("review_issue")] else "blocked"
            )
        elif focus["phase"] == "verify_mvp":
            item["step"] = "verify"
    for change, state in states.items():
        if change in preparing:
            continue
        tasks = state.apply["tasks"]
        graph = analyze(tasks)
        for task in tasks:
            text = task["description"]
            n = text.split()[0]
            key = f"{change}:{n}"
            owner = f"{change}/{paths[change][n][1]}"
            descriptions[key], owners[key] = text, owner
            edges[key] = [f"{change}:{p}" for p in graph["dependencies"][n]]
            edges[key].extend(plan.get(owner, {}).get("requires", []))
    return edges, descriptions, owners, ready, proven


def _rank(plan, edges, owners, proven):
    try:
        order = list(TopologicalSorter(edges).static_order())
    except CycleError as exc:
        raise StateError(
            "Цикл зависимостей проекта — " + " → ".join(reversed(exc.args[1]))
        ) from exc

    # A recorded pass cannot unlock downstream work through a stale prerequisite.
    missing = {}
    for node in order:
        missing[node] = set().union(*(missing[p] for p in edges[node]))
        if node in plan:
            plan[node]["waiting_for"] = sorted(missing[node])
            if missing[node] or node not in proven:
                missing[node].add(node)
    mvp = any(missing[k] for k in plan)

    # Inherit the best consumer priority, then prefer the longest remaining path.
    scores = {}
    if mvp:
        for key in plan:
            if missing[key]:
                scores[key] = (plan[key]["priority"], 0, key)
    else:
        for node, owner in owners.items():
            if owner in plan:
                scores[node] = (plan[owner]["priority"], 0, owner)
    for node in reversed(order):
        if node not in scores:
            continue
        priority, distance, goal = scores[node]
        if node in plan:
            plan[node].update(effective_priority=priority, unlocks=goal)
        for dep in edges[node]:
            # Confirmed milestones no longer inherit their consumers' urgency.
            if dep in plan and not missing[dep]:
                continue
            score = (priority, distance - 1, goal)
            if dep not in scores or score < scores[dep]:
                scores[dep] = score

    return mvp, missing, scores


def _order(result, plan, states):
    edges, descriptions, owners, ready, proven = _graph(result, plan, states)
    mvp, missing, scores = _rank(plan, edges, owners, proven)
    result["phase"] = "mvp" if mvp else "extensions"
    ranked = sorted(plan, key=lambda k: scores.get(k, (plan[k]["priority"], 0, k)))
    result["epics"] = {k: plan[k] for k in ranked}
    targets = {}
    for key in ranked:
        if mvp and (not missing[key] or key in proven):
            continue
        for node in sorted(ready[key]):
            if node not in scores:
                continue
            if missing[node]:
                result["waiting"][node] = "Требуется MVP " + ", ".join(
                    sorted(missing[node])
                )
            else:
                targets.setdefault(node, key)
    candidates = sorted(targets, key=lambda n: (scores[n], n))
    chosen, waiting = select_batch(descriptions, candidates)
    result["waiting"].update(waiting)
    result.update(candidates=candidates, batch=chosen, targets=targets, checkpoints={})
    for key in chosen:
        change, number = key.split(":")
        cp = checkpoint(states[change], number)
        if not cp or cp["done"]:
            raise StateError(f"Не подтверждена открытая задача {key}")
        result["checkpoints"][key] = cp
    result["deferred"] = [
        f"{change}:{t['description'].split()[0]}"
        for change, state in states.items()
        if not pending_artifacts(state)
        for t in state.apply["tasks"]
        if not t["done"] and f"{change}:{t['description'].split()[0]}" not in scores
    ]
    for key, item in result["epics"].items():
        if item["waiting_for"]:
            item["step"] = "blocked"
            item["next"] = "Требуется MVP " + ", ".join(item["waiting_for"])
        elif any(targets[n] == key for n in chosen):
            item["step"] = "implement"
        elif key in targets.values():
            item["step"] = "waiting"
        elif "step" not in item:
            item["step"] = "blocked" if missing[key] else "accepted"
    pending = next((k for k in ranked if plan[k]["step"] in LEAD_STEPS), None)
    if pending and (not chosen or scores[pending][:2] <= scores[chosen[0]][:2]):
        step = plan[pending]["step"]
        item = plan[pending]
        result.update(
            change=item["change"], epic=item["epic"], artifact=item.get("artifact")
        )
        reason = f"{pending} — " + _reason(item)
    elif chosen:
        step, reason = (
            "implement",
            "Сверить сценарии и независимость областей выбранных задач.",
        )
    elif mvp or any(t["blockers"] for t in plan.values()):
        step, reason = "blocked", "Проверьте препятствия активных эпиков."
    else:
        step, reason = _completion(result, states)
    if issue := skill_issue(step):
        raise StateError(issue)
    result.update(step=step, next=reason)


def _reason(item):
    return item.get("next") or (item["issues"] or item["focus"]["proof_issues"])[0]


def _completion(result, states):
    """Reuse the local full acceptance gate after the last active task."""
    completion = {}
    for item in result["epics"].values():
        change = item["change"]
        if change in completion or states[change].apply["state"] != "all_done":
            continue
        local = next_step(states[change], result["build"])
        completion[change] = {
            k: local[k] for k in ("step", "next", "issues", "evidence_issues")
        }
    result["completion"] = completion
    if not completion:
        return (
            "focus",
            "Проверить отложенные задачи и согласовать следующую цель проекта.",
        )
    # Surface incomplete evidence before recommending any package for closure.
    change = next(
        (name for name, entry in completion.items() if entry["step"] != "finish"),
        next(iter(completion)),
    )
    result["change"] = change
    return completion[change]["step"], change + " — " + completion[change]["next"]


def for_change(queue, change):
    """Keep local checks and handoffs on the same project decision."""
    prefix = change + ":"
    items = {k: v for k, v in queue["epics"].items() if v["change"] == change}
    owners = {
        n.removeprefix(prefix): k.split("/")[1]
        for n, k in queue["targets"].items()
        if n.startswith(prefix)
    }
    batch = [n.removeprefix(prefix) for n in queue["batch"] if n.startswith(prefix)]
    waiting = {
        n.removeprefix(prefix): reason
        for n, reason in queue["waiting"].items()
        if n.startswith(prefix)
    }
    pending = next((k for k, v in items.items() if v["step"] in LEAD_STEPS), None)
    primary = items[pending or next(iter(items))]["epic"] if items else None
    if batch:
        primary = owners[batch[0]]
    step = "implement" if batch else items[pending]["step"] if pending else "blocked"
    reason = "Вне текущей группы проекта. Сверьте spydell check next."
    if batch:
        reason = "Выполнять только выбранную группу проекта."
    elif pending:
        reason = _reason(items[pending])
    elif waiting:
        reason = next(iter(waiting.values()))
    elif blocked := next(
        (v for v in items.values() if v["step"] == "blocked" and v.get("next")), None
    ):
        reason = blocked["next"]
    elif items and all(item["step"] == "accepted" for item in items.values()):
        step, reason = (
            "focus",
            "MVP подтверждены. Сверьте оставшуюся работу с очередью проекта.",
        )
    return {
        "goal": queue["goal"],
        "phase": queue["phase"],
        "step": step,
        "reason": reason,
        "primary": primary,
        "owners": owners,
        "batch": batch,
        "waiting": waiting,
        "epics": items,
    }
