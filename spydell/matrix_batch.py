"""Read-only checks of active changes and comparisons of supplied matrix snapshots."""

import re
from collections import Counter, defaultdict

from . import constraints, priorities, trace
from .acceptance import analysis_for
from .artifacts import compare_matrix, derive
from .state import identifier


def _compare(before, after):
    diff = compare_matrix(before, after)
    for snapshot, key in ((before, "before_issues"), (after, "issues")):
        if not isinstance(snapshot.get("complete"), bool) or not all(
            isinstance(issue, str) for issue in snapshot["issues"]
        ):
            raise ValueError("Нужны complete и список текстовых замечаний issues")
        if not snapshot["rows"] and not diff[key]:
            diff[key].append("Нет сценариев в снимке матрицы")
    changed = any(diff[k] for k in ("removed", "added", "origins_removed", "origins_added"))
    complete = diff.pop("unchanged")
    status = "links_changed" if changed else "unchanged" if complete else "incomplete"
    return dict(diff, status=status, complete=complete, links_changed=changed,
                before_complete=bool(before["rows"]) and not diff["before_issues"],
                after_complete=bool(after["rows"]) and not diff["issues"])


def _report(operation, results, issues, details, **extra):
    counts = Counter(item["status"] for item in results)
    summary = dict(total=len(results), errors=counts["error"], checked=counts["checked"],
                   links_changed=counts["links_changed"], incomplete=counts["incomplete"],
                   unchanged=counts["unchanged"])
    for key in ("removed", "added"):
        summary[key] = sum(len(item.get(key, ())) for item in results)
    if not details:
        for item in results:
            if item["status"] == "error":
                continue
            for key in ("before_revision", "revision", "authorized"):
                item.pop(key, None)
            for key in ("removed", "added", "origins_removed", "origins_added", "before_issues", "issues"):
                if entries := item.pop(key, None):
                    item[key + "_count"] = len(entries)
                    if key == "issues":
                        item[key] = entries[:1]
    complete = not issues and all(item["complete"] for item in results)
    return dict(operation=operation, authorized=False, complete=complete,
                summary=summary, results=results, issues=issues, **extra)


def _validate(args):
    if not isinstance(args, dict) or not isinstance(args.get("details", False), bool):
        raise ValueError("Нужен объект запроса, details может быть только логическим значением")
    pairs = "pairs" in args
    items = args.get("pairs" if pairs else "changes")
    if not isinstance(items, list) or not 1 <= len(items) <= 128:
        raise ValueError("Нужно от 1 до 128 элементов в changes или pairs")
    if pairs:
        if set(args) - {"pairs", "details"}:
            raise ValueError("Для сравнения допустимы pairs и details")
        snapshots = (pair.get(key) for pair in items if isinstance(pair, dict)
                     for key in ("before", "after"))
    else:
        if set(args) - {"changes", "baseline", "export", "details"} or not isinstance(args.get("export", False), bool):
            raise ValueError("Допустимы changes, baseline, details и логический export")
        if not all(isinstance(name, str) and identifier(name) for name in items) or len(set(items)) != len(items):
            raise ValueError("Нужны уникальные имена изменений")
        snapshots = args.get("baseline", [])
        if "baseline" in args and (
            not isinstance(snapshots, list) or len(snapshots) != len(items)
            or not all(isinstance(s, dict) and s.get("change") in items for s in snapshots)
            or len({s["change"] for s in snapshots}) != len(items)
        ):
            raise ValueError("Нужен один снимок baseline на каждое изменение")
    if sum(len(s["rows"]) for s in snapshots
           if isinstance(s, dict) and isinstance(s.get("rows"), list)) > 20000:
        raise ValueError("Допустимо не более 20 000 строк во входных снимках")


def run(project, args):
    """Check selected packages or compare explicit snapshots without reading archived paths."""
    _validate(args)
    if "pairs" not in args:
        return _check(project, args)
    results = []
    for index, pair in enumerate(args["pairs"]):
        try:
            if not isinstance(pair, dict) or set(pair) != {"before", "after"}:
                raise ValueError("Нужна пара снимков before и after")
            results.append(_compare(pair["before"], pair["after"]))
        except ValueError as exc:
            results.append(dict(index=index, status="error", complete=False, issues=[str(exc)]))
    return _report("matrices_compare", results, [], args.get("details"))


_DELTA = re.compile(r"##\s+(ADDED|MODIFIED|REMOVED|RENAMED) Requirements(?:[ \t]+#+)?$", re.I)
_RENAME = re.compile(r"[-*+]?\s*(FROM|TO):\s*`?###\s*Requirement:\s*(.+?)`?$")


def _requirements(analysis):
    """The scenario index includes removed headings but omits FROM/TO list items."""
    for path, headings in analysis.index.headings.items():
        capability = path.removeprefix("specs/").removesuffix("/spec.md")
        lines = headings.items()
        if any(text.upper().startswith("## RENAMED") for text in headings.values()):
            lines = trace._lines(analysis.state.directory / path)
        section = None
        for line, text in lines:
            if text.startswith("## "):
                section = match[1].lower() if (match := _DELTA.fullmatch(text)) else None
                continue
            if section == "renamed" and (match := _RENAME.fullmatch(text)):
                operation, title = "renamed_" + match[1].lower(), match[2]
            elif section and text.startswith("### Requirement:"):
                operation, title = section, text.partition(":")[2]
            else:
                continue
            title = re.sub(r"[ \t]+#+$", "", title.strip())
            yield (capability, title), dict(change=analysis.state.directory.name,
                                            operation=operation, source=f"{path}:{line}")


def _check(project, args):
    catalog = project.catalog()
    baseline = {s["change"]: s for s in args.get("baseline", [])}
    results, issues, states, snapshots = [], [], [], []
    groups, dependencies = defaultdict(list), defaultdict(set)
    try:
        if priorities.configured(project):
            _, plan = priorities.priorities(project.planning / "openspec/priorities.md")
            for epic in plan.values():
                if epic["change"] in args["changes"]:
                    dependencies[epic["change"]].update(plan[key]["change"] for key in epic["requires"])
    except (OSError, ValueError) as exc:
        issues.append(f"openspec/priorities.md — {exc}")
    for change in args["changes"]:
        try:
            state = project.read(change, catalog=catalog)
            analysis = analysis_for(state, project)
            view = derive(project, state, "matrix", analysis=analysis)
            states.append(state)
            for key, source in _requirements(analysis):
                groups[key].append(source)
            required = dependencies[change]
            required.update(ref.partition(":")[0] for refs in analysis.requirements[0].values() for ref in refs)
            required.update(name or alias for alias, name in constraints._archive_names(state.directory).items())
            required.discard(change)
            if args.get("export"):
                snapshots.append(view)
            if change in baseline:
                item = _compare(baseline[change], view)
            else:
                gaps = compare_matrix(view, view)["issues"]
                item = dict(change=change, revision=view["revision"], issues=gaps,
                            status="incomplete" if gaps else "checked", complete=not gaps)
            results.append(item)
        except (OSError, ValueError) as exc:
            results.append(dict(change=change, status="error", complete=False, issues=[str(exc)]))
    for state in states:
        try:
            state.check_current()
        except (OSError, ValueError) as exc:
            issues.append(f"{state.directory.name} — {exc}")
    overlaps = [dict(capability=capability, requirement=title, sources=sources)
                for (capability, title), sources in sorted(groups.items())
                if len({s["change"] for s in sources}) > 1]
    if overlaps:
        issues.append(f"Пересечения требований между изменениями: {len(overlaps)}")
    export = {"snapshots": snapshots} if args.get("export") else {}
    return _report("matrices_check", results, issues, args.get("details"), overlaps=overlaps,
                   dependencies={name: sorted(refs) for name, refs in dependencies.items()}, **export)
