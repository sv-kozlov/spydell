"""Compact status and conclusion. Filters never alter the plan or hide a blocker."""

from ..formats import decode_json
from . import portable
from .evidence import summarize
from .history import history, mark_other_builds
from .leases import pending_runs
from .opinions import KINDS
from .schema import require
from .selection import select
from .store import load, local


def _facts(report):
    return {
        (
            r["check_id"],
            r["stage"],
            r["environment"],
            a["run_id"],
            a["attempt_id"],
            a["status"],
        )
        for r in report["obligations"]
        for a in r["attempts"]
        if a["reason"] not in ("wrong_build", "stale_plan")
    }


def _outdated(public, state, runs, build):
    if public["revision"] != state["revision"] or public["build"] != build:
        return True
    if not runs:
        return False
    active = set()
    for run in runs:
        doc = run["doc"]
        if doc["revision"] == state["revision"] and doc["build"] == build:
            if run["trusted"] and doc["versions"] != public["versions"]:
                return True
            active.add(doc["run_id"])
    current = summarize(state, [r for r in runs if r["doc"]["run_id"] in active], build)
    known = _facts(public)
    open_keys = {
        (r["check_id"], r["stage"], r["environment"])
        for r in public["obligations"]
        if r["status"] != "passed"
    }
    changed = [
        f
        for f in _facts(current)
        if f not in known and (f[-1] != "passed" or f[:3] in open_keys)
    ]
    if changed:
        from .plan import digest

        seen = set(public.get("delivery_ids", []))
        if any(digest(f[:5]) not in seen or f[-1] != "passed" for f in changed):
            return True
    return any(item not in public["unclosed_runs"] for item in current["unclosed_runs"])


def _include_pending(result, pending):
    if not pending:
        return
    known = {row["run_id"] for row in result["unclosed_runs"]}
    result["unclosed_runs"].extend(row for row in pending if row["run_id"] not in known)
    result["complete"] = False
    result["reason"] = result["reason"] or "unclosed_run"


def published(project, change, build):
    result = portable.read(project, change, build=build)
    result["publication_outdated"] = False
    if not result["archived"]:
        state = load(project, change)
        pending = pending_runs(project, state, build or result["build"])
        result["publication_outdated"] = bool(pending) or _outdated(
            result,
            state,
            history(project, state, build or result["build"]),
            build or result["build"],
        )
        _include_pending(result, pending)
        if result["publication_outdated"]:
            result["complete"] = False
    result["expected_build"] = build
    if result["publication_outdated"] or result["reason"] in (
        "wrong_build",
        "plan_mismatch",
        "unverifiable_plan",
    ):
        for key in ("decisions", "findings"):
            result["historical_" + key], result[key] = result[key], []
    return result


def report(project, args, *, status_only=False):
    change, build = args["change"], args["build"]
    source = args.get(
        "source", "local" if args["operation"] == "status" else "published"
    )
    require(source in ("local", "published"), "source")
    if source == "published":
        require("selection" not in args, "published_selection_fixed")
        result = published(project, change, build)
        result.pop("cases", None)
        result.pop("selection", None)
        result.pop("delivery_ids", None)
    else:
        state = load(project, change)
        require(state["mode"] == "v2", "missing_plan")
        selection = decode_json(args["selection"]) if "selection" in args else None
        pending = pending_runs(project, state, build)
        runs = history(project, state, build)
        result = summarize(state, runs, build, selection)
        _include_pending(result, pending)
        mark_other_builds(project, state, result, build)
        result.update(
            source=source,
            build=build,
            revision=state["revision"],
            change=change,
            project=state["project"],
            decisions=[],
            findings=[],
            gaps=select(project, state, {})["gaps"],
            publication_outdated=False,
        )
        if result["gaps"]:
            result["complete"] = False
        if local(
            project.planning, "openspec/changes/" + change + "/acceptance/results.json"
        ).exists():
            public = portable.read(project, change, build=build)
            result["publication_outdated"] = bool(pending) or _outdated(
                public, state, runs, build
            )
            if not result["publication_outdated"]:
                result.update(
                    decisions=public["decisions"], findings=public["findings"]
                )
    if status_only:
        return dict(change=change, build=build, source=source,
                    **{k: result[k] for k in ("revision", "complete") if k in result})
    reviews = dict.fromkeys(KINDS, "pending")
    reviews.update((d["kind"], d["outcome"]) for d in result["decisions"])
    findings = {(d["run_id"], d["attempt_id"]): d for d in result["findings"]}
    pending = []
    for row in result["obligations"]:
        if row["status"] == "passed":
            continue
        entry = {
            k: row[k]
            for k in (
                "check_id",
                "stage",
                "environment",
                "executor",
                "reason",
                "step_id",
                "run_id",
                "attempt_id",
                "status",
            )
            if k in row
        }
        defect = findings.get((row.get("run_id"), row.get("attempt_id")), {})
        pending.append(
            dict(
                entry,
                owner=defect.get("owner", row.get("owner", "unassigned")),
                defect=defect.get("id"),
                retest=defect.get("retest", "repeat_check"),
            )
        )
    result.update(
        pending=pending,
        next_check=pending[0]["check_id"] if pending else None,
        total=len(result["obligations"]),
        reviews=reviews,
        authorized=False,
        attempts=sum(len(r["attempts"]) for r in result["obligations"]),
    )
    if "case" in args:
        result["obligations"] = [
            r for r in result["obligations"] if r["check_id"] == args["case"]
        ]
        require(result["obligations"], "unknown_check")
    return result
