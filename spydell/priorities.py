"""One project queue over the active OpenSpec changes, without another task list."""

import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from . import constraints, trace
from .actions import next_step, pending_artifacts
from .compat import skill_issue
from .execution import checkpoint
from .focus import GOAL_PREFIX, plan_line, select_batch, task_checks
from .acceptance import analysis_for
from .readiness import assess
from .state import StateError, identifier, stamp

LEAD_STEPS = {"spec", "tasks", "review", "verify"}
PRIORITY_ALIASES = {
    "инициатива": "initiative",
    "эпик": "epic",
    "приоритет": "priority",
    "требует mvp": "requires mvp",
}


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
    return priorities_text(path.read_text(encoding="utf-8"))


def priorities_text(text):
    goals = [
        s.partition(":")[2].strip()
        for _, s in trace._visible_lines(text)
        if plan_line(s).startswith(GOAL_PREFIX)
    ]
    if len(goals) != 1 or goals[0] in ("", "?"):
        raise StateError("Укажите одну цель проекта в priorities.md")
    issues, plan, ranks = [], {}, {}
    lines = list(trace.acceptance_lines(text))
    for location, source in trace._rows(Path("priorities.md"), issues, keys=("epic", "эпик"), lines=lines):
        row = {PRIORITY_ALIASES.get(k, k): v for k, v in source.items()}
        if len(row) != len(source) or set(row) != {"initiative", "epic", "priority", "requires mvp"}:
            raise StateError(f"{location} — проверьте заголовки таблицы приоритетов")
        key, initiative = row["epic"], row["initiative"]
        if initiative in ("", "?"):
            raise StateError(f"{location} — укажите инициативу")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", key) or key in plan:
            raise StateError(f"{location} — неверный или повторный эпик {key}")
        change, epic = key.split("/")
        identifier(change)
        if not re.fullmatch(r"[1-9]\d*\.[1-9]\d*", row["priority"]):
            raise StateError(f"{location} — нужен приоритет вида 1.2")
        rank = list(map(int, row["priority"].split(".")))
        if ranks.setdefault(initiative, rank[0]) != rank[0]:
            raise StateError(f"{location} — разные приоритеты инициативы {initiative}")
        needs = row["requires mvp"]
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


def schedule(catalog, build, *, sources=None):
    project = catalog.project
    names = sorted(identifier(name) for name in catalog.names)
    if len(set(names)) != len(names):
        raise StateError("Изменение не найдено однозначно")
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
    holds = {}
    for name in names:
        if reason := constraints.hold(project.planning / "openspec/changes" / name):
            holds[name] = reason
    result["holds"] = holds
    proposals = holds.copy()
    states = {}
    if not configured(project):
        from .discovery import draft

        proposal = draft(project.planning, names, holds, sources=sources)
        catalog.check_current()
        return dict(
            result,
            draft=proposal,
            step="focus",
            next="Ведущий сверяет источники в draft, заполняет пропуски в draft.markdown и проверяет очередь. Уточнить только спорный выбор.",
            decision={
                "agent": "spydell",
                "reason": "Нет openspec/priorities.md",
                "question": "Какой сквозной результат проекта нужен первым?",
            },
        ), states
    path = project.planning / "openspec/priorities.md"
    original = path.read_bytes()
    goal, plan = priorities(path)
    from .discovery import project_goal

    declared = project_goal(project.planning)
    if declared["status"] == "conflict":
        raise StateError(f"Расходятся цели проекта: {declared['candidates']}")
    for line, text in trace._lines(path):
        if plan_line(text).startswith("Pause:"):
            name, _, reason = text.partition(":")[2].strip().partition(" — ")
            if name not in names or not reason.strip():
                raise StateError(
                    f"priorities.md:{line} — укажите пакет и основание паузы"
                )
            holds.setdefault(name, f"priorities.md:{line} — {reason}")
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
        states[change] = project.read(change, catalog=catalog)
    result["archives"] = {
        name: constraints.archives(state.directory) for name, state in states.items()
    }
    analyses = {name: analysis_for(state, project) for name, state in states.items()}
    _order(result, plan, states, analyses)
    if (
        not configured(project)
        or original != path.read_bytes()
        or any(
            constraints.hold(s.directory) != proposals.get(k) for k, s in states.items()
        )
        or any(
            constraints.archives(s.directory) != result["archives"][k]
            for k, s in states.items()
        )
        or any(stamp(s.directory) != before[k] for k, s in states.items())
    ):
        raise StateError("При выборе шага проекта изменились приоритеты или пакеты")
    catalog.check_current()
    return result, analyses


def _graph(result, plan, states, analyses):
    # Task nodes use change:number. Milestones use change/epic and require proof.
    edges, descriptions, owners, ready, proven = {}, {}, {}, {}, set()
    titles, paths, links, dependencies = {}, {}, {}, {}
    unavailable = set()
    eligible = set()
    preparing = {
        name: next_step(state, result["build"])
        for name, state in states.items()
        if pending_artifacts(state)
    }
    for key, item in plan.items():
        change, epic = item["change"], item["epic"]
        state = states[change]
        item.update(blockers={}, issues=[])
        if change in result["holds"]:
            reason = result["holds"][change]
            item.update(step="blocked", issues=[reason], next=reason)
            edges[key], ready[key] = [], set()
            continue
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
            edges[key] = list(item["requires"])
            ready[key] = set()
            continue
        gate = assess(state, epic=epic, include_tree=True, build=result["build"],
                      analysis=analyses[change])
        if "tree" not in gate:
            issues = gate["issues"] or ["Нет дерева задач"]
            item.update(step="blocked", issues=issues, next=issues[0])
            edges[key], ready[key] = list(item["requires"]), set()
            unavailable.add(change)
            continue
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
        links[change] = gate["links"]
        dependencies[change] = gate["dependencies"]
        target = f"{change}:{focus['target']}"
        edges[key] = [target]
        item.update(
            focus=focus,
            revision=gate["revision"],
            issues=gate["issues"],
            blockers=gate["blockers"],
        )
        ready[key] = {f"{change}:{n}" for n in gate["candidates"]}
        if not gate["issues"]:
            eligible.update(
                f"{change}:{n}" for n in gate["ready"] if n not in gate["blockers"]
            )
        if (
            not gate["issues"]
            and focus["target"] not in gate["blockers"]
            and focus["phase"] in ("acceptance", "extensions")
        ):
            proven.add(key)
        if gate["issues"]:
            item["step"] = (
                "review" if gate["issues"] == [gate.get("review_issue")] else "blocked"
            )
        elif focus["phase"] == "verify_mvp" and focus["target"] not in gate["blockers"]:
            item["step"] = "verify"
    for change, state in states.items():
        if change not in paths or change in unavailable:
            continue
        tasks = state.apply["tasks"]
        for task in tasks:
            text = task["description"]
            n = text.split()[0]
            key = f"{change}:{n}"
            owner = f"{change}/{paths[change][n][1]}"
            descriptions[key], owners[key] = text, owner
            edges[key] = [f"{change}:{p}" for p in dependencies[change][n]]
            edges[key].extend(plan.get(owner, {}).get("requires", []))
    for key, item in plan.items():
        name = item["change"]
        if name in unavailable:
            ready[key] = set()
            edges[key] = list(item["requires"])
            proven.discard(key)
            item.update(step="blocked", next="Сверьте дерево пакета")
        if name in result["holds"]:
            continue
        for upstream in result["archives"][name]:
            archive = "archive:" + upstream
            # The consumer still needs release work after the provider's MVP passed.
            milestones = [k for k, v in plan.items() if v["change"] == upstream]
            edges[archive] = milestones + [
                f"{upstream}:{n}"
                for k in milestones
                if k in proven and upstream not in unavailable
                for n in plan[k]["focus"]["acceptance"]
            ]
            edges[key].append(archive)
            for node, owner in owners.items():
                if owner == key:
                    edges[node].append(archive)

    for node in owners:
        change, n = node.split(":")
        for dep in links[change].get(n, []):
            provider, number = dep.split(":")
            owner = owners.get(dep)
            if owner not in plan:
                edges[node].append("proof:" + dep)
                edges.setdefault("proof:" + dep, [])
                continue
            item = plan[owner]
            if number == item["focus"]["target"]:
                edges[node].append(owner)
                continue
            proof = "proof:" + dep
            edges[node].append(proof)
            edges[proof] = [dep]
            # An explicit consumer can require a task outside the provider's own MVP.
            # Only that task and its local prerequisites enter this branch.
            stack, visited = [dep], set()
            while stack:
                current = stack.pop()
                if current in visited or current not in owners:
                    continue
                visited.add(current)
                if current in eligible:
                    ready[owner].add(current)
                stack.extend(edges[current])
            directory = states[provider].directory
            cp = checkpoint(states[provider], number)
            if item["issues"] or number in item["blockers"] or not cp or not cp["done"]:
                continue
            checks, issues = task_checks(directory, number, index=analyses[provider].index)
            if (
                checks
                and not issues
                and result["build"]
                and not trace.results(
                    directory, item["revision"], checks, result["build"], index=analyses[provider].index
                )[2]
            ):
                proven.add(proof)
            else:
                item.setdefault("verify_tasks", []).append(number)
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
        if (node in plan or node.startswith(("proof:", "archive:"))) and (
            missing[node] or node not in proven
        ):
            missing[node].add(node)
    mvp = any(missing[k] for k in plan)

    # Inherit the best consumer priority, then prefer the longest remaining path.
    scores = {}
    acceptance = {
        key: item["focus"]["acceptance"]
        for key, item in plan.items()
        if key in proven and not missing[key] and item["focus"]["acceptance"]
    }
    if mvp or acceptance:
        for key in plan:
            if missing[key]:
                scores[key] = (plan[key]["priority"], 0, key)
        for key, numbers in acceptance.items():
            for n in numbers:
                scores[plan[key]["change"] + ":" + n] = (plan[key]["priority"], 0, key)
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
            if (dep in plan or dep.startswith("proof:")) and not missing[dep]:
                continue
            score = (priority, distance - 1, goal)
            if dep not in scores or score < scores[dep]:
                scores[dep] = score

    return (
        ("mvp" if mvp else "acceptance" if acceptance else "extensions"),
        missing,
        scores,
    )


def _order(result, plan, states, analyses):
    edges, descriptions, owners, ready, proven = _graph(result, plan, states, analyses)
    phase, missing, scores = _rank(plan, edges, owners, proven)
    result["phase"] = phase
    ranked = sorted(plan, key=lambda k: scores.get(k, (plan[k]["priority"], 0, k)))
    result["epics"] = {k: plan[k] for k in ranked}
    targets = {}
    for node in owners:
        if missing[node]:
            result["waiting"][node] = "Требуется " + ", ".join(sorted(missing[node]))
    for key in ranked:
        for node in sorted(ready[key]):
            if node not in scores:
                continue
            if not missing[node]:
                targets.setdefault(node, key)
                priority, _, goal = scores[node]
                if priority < plan[key].get(
                    "effective_priority", plan[key]["priority"]
                ):
                    plan[key].update(effective_priority=priority, unlocks=goal)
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
        if any(targets[n] == key for n in chosen):
            item["step"] = "implement"
        elif key in targets.values():
            item["step"] = "waiting"
        elif item["waiting_for"]:
            item["step"] = "blocked"
            item["next"] = "Требуется " + ", ".join(item["waiting_for"])
        elif item.get("verify_tasks") and item.get("step") != "verify":
            item.update(
                step="verify",
                next="Подтвердить задачи " + ", ".join(item["verify_tasks"]),
            )
        elif "step" not in item:
            item["step"] = (
                "blocked"
                if missing[key] or item["focus"]["phase"] == "acceptance"
                else "accepted"
            )
    pending = next((k for k in ranked if plan[k]["step"] in LEAD_STEPS), None)
    if pending and (
        not chosen
        or scores.get(pending, (plan[pending]["priority"], 0))[:2]
        <= scores[chosen[0]][:2]
    ):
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
    elif upstream := next(
        (
            name
            for names in result["archives"].values()
            for name in names
            if name in states
            and states[name].apply["state"] == "all_done"
            and all(not missing[k] for k, v in plan.items() if v["change"] == name)
        ),
        None,
    ):
        local = next_step(states[upstream], result["build"], analysis=analyses[upstream])
        result["change"] = upstream
        step, reason = local["step"], upstream + " — " + local["next"]
    elif phase != "extensions" or any(t["blockers"] for t in plan.values()):
        step, reason = "blocked", "Проверьте препятствия активных эпиков."
    else:
        step, reason = _completion(result, states, analyses)
    if issue := skill_issue(step):
        raise StateError(issue)
    if step in ("blocked", "focus"):
        key = next((k for k in ranked if plan[k]["step"] == "blocked"), None)
        decision = _decision(key, plan.get(key), reason)
        result["decision"] = decision
        reason = decision["reason"] + ". " + decision["recommendation"]
    result.update(step=step, next=reason)


def _decision(key, item, reason):
    """The lead resolves technical ties. Only product tradeoffs need the owner."""
    if not item:
        return {
            "agent": "spydell",
            "reason": reason,
            "recommendation": "Сопоставить оставшиеся ветки с целью проекта.",
            "question": "Какой следующий результат важнее для проекта?",
        }
    problems = item["issues"] + [
        v for values in item["blockers"].values() for v in values
    ]
    cause = item.get("next") or (problems or [reason])[0]
    if key and (item.get("next") or "").startswith(("proposal.md:", "priorities.md:")):
        return {
            "agent": "spydell",
            "epic": key,
            "reason": f"{key} — {cause}",
            "recommendation": "Сохранить ограничение и сверить активную замену с целью проекта.",
            "question": "Какой из доступных результатов взять первым?",
        }
    if item["waiting_for"]:
        advice = "Проверить предпосылку у источника. Уточнить границу зависимости и продолжить независимую часть."
    elif item.get("blockers"):
        advice = "Проверить условие у источника. Сохранить блокировку только на затронутой ветке."
    else:
        advice = (
            "Сверить решение и план с дорожной картой. Сохранить явные ограничения."
        )
    return {
        "agent": "spydell",
        "epic": key,
        "reason": f"{key} — {cause}",
        "recommendation": advice,
        "question": f"Сохранить приоритет {key} до снятия препятствия или выбрать другой результат первым?",
    }


def _reason(item):
    return item.get("next") or (item["issues"] or item["focus"]["proof_issues"])[0]


def _completion(result, states, analyses):
    """Reuse the local full acceptance gate after the last active task."""
    completion = {}
    for item in result["epics"].values():
        change = item["change"]
        if change in completion or states[change].apply["state"] != "all_done":
            continue
        local = next_step(states[change], result["build"], analysis=analyses[change])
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
        "hold": queue["holds"].get(change),
        "phase": queue["phase"],
        "step": step,
        "reason": reason,
        "primary": primary,
        "owners": owners,
        "batch": batch,
        "waiting": waiting,
        "epics": items,
    }
