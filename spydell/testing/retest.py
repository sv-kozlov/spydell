"""Plan the confirmation of one reported defect. Never transfer an old pass."""

from .history import history
from .leases import pending_runs
from .contracts import failed_effect
from .selection import select
from .schema import require
from .evidence import summarize


def retest(project, state, args):
    previous, target = args["from_build"], args["build"]
    require(previous != target, "same_build")
    matches = history(project, state, run_id=args["run_id"])
    require(len(matches) == 1 and matches[0]["trusted"], "unknown_or_conflicting_run")
    doc = matches[0]["doc"]
    require(doc["build"] == previous, "wrong_build")
    source = next(
        (a for a in doc["attempts"] if a["attempt_id"] == args["attempt_id"]), None
    )
    require(source is not None, "unknown_attempt")
    step = next((s for s in source.get("steps", []) if s["status"] == "failed"), None)
    failed = step or source
    # Read the original observation even if the current plan has changed.
    is_failure = failed["status"] == "failed" or failed_effect(source)
    require(is_failure and failed.get("proof") and failed.get("observed"), "not_failed")
    for fact in (source, failed):
        if fact.get("defect"):
            require(fact["defect"] == args["defect"], "wrong_defect")
    origin = source["check_id"]
    affected = select(project, state, dict(args, view="change"))
    gaps = list(affected["gaps"])
    matching = next(
        (
            row
            for row in state["obligations"]
            if all(
                row[k] == source[k]
                for k in ("check_id", "environment", "stage", "method", "executor")
            )
        ),
        None,
    )
    if not matching or (
        step
        and not any(
            s["id"] == step["id"]
            for s in state["cards"].get(matching["case"], {}).get("steps", [])
        )
    ):
        gaps.append({"code": "unmapped_failure", "check_id": origin})
    if not affected["affected"]:
        gaps.append({"code": "unconfirmed_impact"})
    if pending_runs(project, state, target):
        gaps.append({"code": "unclosed_run"})
    result = summarize(state, history(project, state, target), target)
    repeat = []
    for row in result["obligations"]:
        key = row["check_id"]
        reasons = affected["reasons"].get(key, [])[:]
        if origin == key:
            reasons.append("defect")
        if reasons:
            repeat.append({**row, "reasons": reasons})
    resolved = (
        repeat
        and not gaps
        and not affected["required_cards"]
        and not result["unclosed_runs"]
        and all(r["status"] == "passed" for r in repeat)
    )
    return dict(
        **{
            k: args[k]
            for k in ("defect", "owner", "from_build", "build", "run_id", "attempt_id")
        },
        check_id=origin,
        step_id=step["id"] if step else None,
        from_revision=doc["revision"],
        revision=state["revision"],
        affected=affected["affected"],
        base=affected["base"],
        repeat=repeat,
        gaps=gaps,
        required_cards=affected["required_cards"],
        status="confirmed" if resolved else "open",
    )
