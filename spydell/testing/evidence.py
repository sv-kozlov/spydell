"""Reconcile local observations against every obligation in a validated plan."""

from collections import defaultdict

from .contracts import reconcile
from .schema import fields, require


def _key(row):
    return row["check_id"], row["environment"], row["stage"]


def _present(value):
    return isinstance(value, str) and bool(value.strip())


def execution_parameters(check):
    return {
        k: v
        for k, v in check.get("parameters", {}).items()
        if k not in ("cost", "detects", "exploration")
    }


def _mismatch(state, row, run, attempt, build):
    doc = run["doc"]
    if not run["trusted"]:
        return "untrusted_source"
    if doc["build"] != build:
        return "wrong_build"
    if attempt.get("case_revision") != row["case_revision"]:
        return "stale_card"
    if doc["revision"] != state["revision"]:
        return "stale_plan"
    for field in ("method", "executor"):
        if attempt[field] != row[field]:
            return "wrong_" + field
    check = state["plan"]["checks"][row["check_id"]]
    if attempt.get("parameters", {}) != execution_parameters(check):
        return "wrong_parameters"
    if row["executor"] == "runner":
        binding = state["catalog"]["bindings"][check["binding"]]
        if attempt.get("adapter") != binding["runner"] or attempt.get(
            "test"
        ) != binding.get("test"):
            return "wrong_binding"
    if row["executor"] == "human":
        actor = attempt.get("actor", doc.get("actor"))
        sources = run["sources"]
        approved = run.get("trusted_sources", sources if len(sources) == 1 else [])
        if not _present(actor) or "record:" + actor not in approved:
            return "missing_actor"
    if row["executor"] != "human" or "channel" in attempt:
        channel = {"direct_ui": "browser", "direct_cli": "cli"}.get(row["method"])
        if channel and attempt.get("channel") != channel:
            return "wrong_channel"


def _observed(item):
    return _present(item.get("observed")) and _present(item.get("proof"))


def unknown_outcome(attempt):
    return (
        attempt["status"] == "outcome_unknown"
        or attempt.get("data_state") == "unknown"
        or any(step["status"] == "outcome_unknown" for step in attempt.get("steps", []))
    )


def confirms(doc, attempt):
    previous = doc.get("previous")
    if (
        _present(previous)
        and previous != doc["run_id"]
        and attempt.get("data_state") == "confirmed"
        and _present(attempt.get("reason"))
        and not unknown_outcome(attempt)
    ):
        return previous


def _evaluate(state, row, attempt):
    status = attempt["status"]
    steps = attempt.get("steps", [])
    expected = (
        [s["id"] for s in state["cards"][row["case"]]["steps"]] if row["case"] else []
    )
    blocked = [s["id"] for s in steps if s["status"] == "blocked"]
    for index, step in enumerate(steps):
        if index >= len(expected):
            return {
                "status": "missing",
                "reason": "unexpected_step",
                "step_id": step["id"],
            }
        if step["id"] != expected[index]:
            return {
                "status": "missing",
                "reason": "missing_step",
                "step_id": expected[index],
            }
        if step.get("channel", attempt.get("channel")) != attempt.get("channel"):
            return {
                "status": "missing",
                "reason": "wrong_channel",
                "step_id": step["id"],
            }
        if step["status"] == "blocked" and _present(step.get("reason")):
            return {
                "status": "blocked",
                "reason": step["reason"],
                "step_id": step["id"],
            }
        if not _observed(step):
            return {
                "status": "missing",
                "reason": "missing_evidence",
                "step_id": step["id"],
            }
        if step["status"] == "failed":
            return {
                "status": "failed",
                "reason": "step_failed",
                "step_id": step["id"],
                "blocked_steps": blocked,
            }
        if step["status"] != "passed":
            return {
                "status": "missing",
                "reason": step["status"],
                "step_id": step["id"],
            }
    if status == "blocked" and _present(attempt.get("reason")):
        return {"status": "blocked", "reason": attempt["reason"]}
    if status not in ("passed", "failed"):
        return {"status": "missing", "reason": status}
    if len(steps) < len(expected):
        return {
            "status": "missing",
            "reason": "missing_step",
            "step_id": expected[len(steps)],
        }
    if (not expected or status == "failed") and not _observed(attempt):
        return {"status": "missing", "reason": "missing_evidence"}
    return {"status": status, "reason": None if status == "passed" else "check_failed"}


def _resolve(attempts, choice):
    if choice:
        selected = [
            a
            for a in attempts
            if a["run_id"] == choice["run_id"]
            and a["attempt_id"] == choice["attempt_id"]
        ]
        require(selected, "selection", "unknown attempt")
    if any(a["reason"] == "conflict" and a["status"] == "missing" for a in attempts):
        return {"status": "missing", "reason": "conflict"}
    confirmed = {a.get("confirms") for a in attempts}
    for a in attempts:
        if a["reason"] == "outcome_unknown" and a["run_id"] not in confirmed:
            return a
    if choice:
        return dict(selected[0], selection_reason=choice["reason"])
    eligible = [a for a in attempts if a["status"] != "missing"]
    if len({a["status"] for a in eligible}) > 1:
        return {"status": "missing", "reason": "selection_required"}
    if not attempts:
        return {"status": "missing", "reason": "no_attempt"}
    return (eligible or attempts)[0]


def _choices(selection):
    choices = {}
    if selection is not None:
        require(isinstance(selection, list), "selection")
        names = "check_id environment stage run_id attempt_id reason"
        for item in selection:
            fields(item, "selection", names, texts=names)
            require(_key(item) not in choices, "selection", "duplicate key")
            choices[_key(item)] = item
    return choices


def summarize(state, runs, build, selection=None):
    """Report formal completeness only. No I/O and no release decision."""
    choices = _choices(selection)
    indexed = defaultdict(list)
    digests = defaultdict(set)
    executions = defaultdict(set)
    unclosed = []
    current = set()
    versions = None
    mixed_versions = False
    for run in runs:
        doc = run["doc"]
        digests[doc["run_id"]].add(run["digest"])
        active = doc["build"] == build and doc["revision"] == state["revision"]
        if active:
            current.add(run["digest"])
        if active and run["trusted"]:
            if versions is None:
                versions = doc["versions"]
            elif doc["versions"] != versions:
                mixed_versions = True
        command = doc["command"]
        if (
            active
            and run["trusted"]
            and (
                command["status"] != "completed"
                or command.get("exit", 0) != 0
                or doc["cleanup"] != "passed"
            )
        ):
            unclosed.append(
                {
                    "run_id": doc["run_id"],
                    "command": command["status"],
                    "cleanup": doc["cleanup"],
                }
            )
        for attempt in doc["attempts"]:
            if active and run["trusted"]:
                executions[attempt["execution_id"]].add(attempt["check_id"])
            indexed[_key(attempt)].append((run, attempt))

    obligations = []
    counts = {"passed": 0, "failed": 0, "blocked": 0, "missing": 0}
    scenarios = defaultdict(list)
    e2e = {r["check_id"] for r in state["obligations"] if r["method"] == "e2e"}
    for row in state["obligations"]:
        attempts = []
        independent = set(
            state["plan"]["checks"][row["check_id"]].get("independent_from", [])
        )
        if row["method"] in ("direct_ui", "direct_cli"):
            independent.update(e2e)
        for run, a in indexed[_key(row)]:
            problem = _mismatch(state, row, run, a, build)
            if len(digests[run["doc"]["run_id"]]) > 1 and run["digest"] in current:
                problem = "conflict"
            if not problem and mixed_versions:
                problem = "build_versions"
            if not problem and executions[a["execution_id"]].intersection(independent):
                problem = "shared_execution"
            outcome = (
                {"status": "missing", "reason": problem}
                if problem
                else _evaluate(state, row, a)
            )
            outcome = reconcile(state, row, run["doc"]["versions"], a, outcome)
            # An interrupted report may lack a channel or step evidence.
            # A matching trusted observation can block credit even if it cannot earn it.
            if (
                run["trusted"]
                and run["digest"] in current
                and problem != "conflict"
                and unknown_outcome(a)
            ):
                outcome.update(status="missing", reason="outcome_unknown")
            elif not problem and (previous := confirms(run["doc"], a)):
                outcome["confirms"] = previous
            attempts.append(
                dict(
                    outcome,
                    run_id=run["doc"]["run_id"],
                    attempt_id=a["attempt_id"],
                    execution_id=a["execution_id"],
                    reported=a["status"],
                    sources=run["sources"],
                    digest=run["digest"],
                )
            )
        outcome = _resolve(attempts, choices.pop(_key(row), None))
        obligations.append(dict(row, **outcome, attempts=attempts))
        counts[outcome["status"]] += 1
        for scenario in row["scenarios"]:
            scenarios[tuple(scenario)].append(outcome["status"] == "passed")
    require(not choices, "selection", "unknown obligation")
    return {
        "reason": "no_obligations"
        if not obligations
        else "unclosed_run"
        if unclosed
        else None,
        "unclosed_runs": unclosed,
        "exclusions": state["plan"]["exclusions"],
        "obligations": obligations,
        "counts": counts,
        "scenarios": {
            "total": len(scenarios),
            "passed": sum(map(all, scenarios.values())),
        },
        "complete": bool(obligations)
        and not unclosed
        and counts["passed"] == len(obligations),
    }
