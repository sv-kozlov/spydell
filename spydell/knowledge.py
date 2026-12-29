"""Structural model shared by live views and offline Git comparisons."""

import hashlib
import json
from pathlib import Path
import re
from collections import Counter

from . import origins, trace
from .domain import scenario_id


def matrix(directory, task_ids, *, index=None):
    """Retain unresolved scenarios as draft rows, never invent a test or a mapping."""
    index = index or trace.Trace(directory)
    links, structural = index.coverage
    issues = list(structural)
    rows = []
    for item in sorted(links, key=lambda x: (x.path, x.line)):
        for location, data in links[item] or [(None, {})]:
            test = trace.test_name(data)
            checks, notes = index.checks(test) if test else ({}, [])
            raw = data.get("tasks", "").strip()
            numbers = [n.strip() for n in raw.split(",")] if raw else []
            source = "acceptance/" + location if location else item.location
            if task_ids and location and "tasks" not in data:
                issues.append(f"{source} — не распознан столбец Tasks в матрице")
            if task_ids and not numbers:
                issues.append(f"{source} — нет связи с задачей")
            if len(set(numbers)) != len(numbers) or any(
                task_ids is not None and n not in task_ids for n in numbers
            ):
                issues.append(f"{source} — проверить номера задач «{raw}»")
            rows.append(
                {
                    **({"profile": data["profile"]} if "profile" in data else {}),
                    "path": item.path,
                    "requirement": item.requirement,
                    "scenario": item.title,
                    **({"scenario_id": stable} if (stable := scenario_id(item.title)) else {}),
                    "spec": item.location,
                    "source": source,
                    **(dict(origin=data["source"], origin_refs=origins.references(data["source"], "scenario"))
                       if "source" in data else {}),
                    "tasks": numbers,
                    "test": test,
                    "checks": list(checks),
                    "qa_cases": [case for case in checks if index.qa_targets.get(case) == item],
                    "unresolved": list(notes),
                    "implementation": data.get("implementation", ""),
                }
            )
    return rows, issues


def _matrix_links(snapshot):
    """Keep row multiplicity and task/check groupings. Ignore presentation and line numbers."""
    if (not isinstance(snapshot, dict) or snapshot.get("operation") != "matrix"
            or snapshot.get("scope") != "change" or not isinstance(snapshot.get("rows"), list)
            or not isinstance(snapshot.get("issues"), list)
            or not isinstance(snapshot.get("unlinked_qa_cases"), list)
            or not all(isinstance(case, str) for case in snapshot["unlinked_qa_cases"])
            or not all(isinstance(snapshot.get(k), str) and snapshot[k].strip()
                       for k in ("revision", "change", "planning"))):
        raise ValueError("Нужен полный JSON из check matrix без фильтров")
    links = Counter()
    for row in snapshot["rows"]:
        if (not isinstance(row, dict)
                or not all(isinstance(row.get(k), str) for k in ("path", "requirement", "scenario"))
                or not all(isinstance(row.get(k), list) and all(isinstance(v, str) for v in row[k])
                           for k in ("checks", "tasks", "unresolved", "qa_cases"))):
            raise ValueError("Некорректная строка матрицы")
        if "scenario_id" in row and (not row["scenario_id"] or row["scenario_id"] != scenario_id(row["scenario"])):
            raise ValueError("Некорректный ID сценария")
        links[(row["path"], row["requirement"], row.get("scenario_id", row["scenario"]),
               tuple(sorted(row["checks"])), tuple(sorted(row["tasks"])), tuple(sorted(row["qa_cases"])))] += 1
    return links


def compare_matrix(before, after):
    """Compare coverage links only. No test result or acceptance carries over."""
    old, new = _matrix_links(before), _matrix_links(after)
    if before["change"] != after["change"]:
        raise ValueError("Матрицы относятся к разным пакетам")
    if before["planning"] != after["planning"] and not same_project(before, after):
        raise ValueError("Матрицы относятся к разным корням планирования")

    def differences(delta):
        return [dict(path=path, requirement=requirement, scenario=scenario, checks=list(checks),
                     tasks=list(tasks), qa_cases=list(qa_cases))
                for path, requirement, scenario, checks, tasks, qa_cases in sorted(delta.elements())]

    def gaps(snapshot):
        issues = list(snapshot["issues"])
        issues.extend(f"qa-plan.md — нет связи {case} с матрицей" for case in snapshot["unlinked_qa_cases"])
        if snapshot.get("complete") is not True and not issues:
            issues.append("Не подтверждена полнота матрицы")
        for row in snapshot["rows"]:
            if row["unresolved"] or not row["checks"] or not row["tasks"]:
                issues.append(f"{row['path']} — неполная связь для «{row['scenario']}»")
        return issues

    previous, current = gaps(before), gaps(after)
    left, right = origins.snapshot(before["rows"]), origins.snapshot(after["rows"])
    return dict(change=after["change"], before_revision=before["revision"], revision=after["revision"],
                origins_removed=origins.changes(left - right), origins_added=origins.changes(right - left),
                removed=differences(old - new), added=differences(new - old),
                before_issues=previous, issues=current, authorized=False,
                unchanged=bool(old) and old == new and left == right and not previous and not current)


def same_project(before, after):
    """Only compare worktrees with matching complete Git ancestry and relative root."""
    git = before.get("git")
    return (isinstance(git, dict) and git == after.get("git") and git.get("roots")
            and isinstance(git.get("path"), str) and git["path"]
            and not Path(git["path"]).is_absolute() and ".." not in Path(git["path"]).parts
            and isinstance(git["roots"], list)
            and all(isinstance(v, str) and re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", v)
                    for v in git["roots"]))


def digest(rows):
    semantic = sorted(origins.snapshot(rows).elements())
    return hashlib.sha256(json.dumps(semantic, sort_keys=True).encode()).hexdigest()


def compact(view, dependencies, detail, max_tokens):
    rows = view["rows"]
    view["origins_digest"] = digest(rows)
    def size():
        return len(json.dumps(view, ensure_ascii=False, separators=(",", ":")))
    if detail != "summary" and (not max_tokens or size() <= 3 * max_tokens):
        return
    view.update(detail="summary", row_count=len(rows),
                requirements=sorted({r["requirement"] for r in rows}),
                impact=origins.impact(rows, dependencies),
                unresolved_origins=[dict(source=row["source"], reference=ref)
                                    for row in rows for ref in row.get("origin_refs", [])
                                    if ref["resolution"] != "resolved"],
                expand="Repeat without detail or max_tokens to retrieve all rows")
    del view["rows"]
    if max_tokens and size() > 3 * max_tokens:
        view["over_budget"] = True
