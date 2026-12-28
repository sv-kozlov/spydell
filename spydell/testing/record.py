"""Observations entered by an assigned person or agent. Never execute a step."""

from ..formats import decode_json
from .evidence import confirms, unknown_outcome
from .history import history, policy, save, validate_run
from .plan import digest
from .schema import require, text
from .store import local


def key(a):
    return a["check_id"], a["environment"], a["stage"]


def record(project, state, args, channel):
    path = local(project.root, args["path"])
    require(path.is_file() and path.stat().st_size <= 8_000_000, "record.path")
    doc = decode_json(path.read_text())
    validate_run(doc)
    require(
        doc["revision"] == state["revision"] and doc["build"] == args["build"],
        "record.version",
    )
    require(len(doc["attempts"]) == 1, "one assignment per record")
    attempt = doc["attempts"][0]
    row = next((r for r in state["obligations"] if key(r) == key(attempt)), None)
    require(
        row
        and row["case"]
        and all(
            row[k] == attempt.get(k) for k in ("case_revision", "method", "executor")
        ),
        "assignment",
    )
    executor = attempt["executor"]
    require(executor in ("human", "agent"), "runner results require import")
    require(channel == "cli" or executor != "human", "human confirmation requires CLI")
    actor = attempt.get("actor")
    text(actor, "actor")
    profile = policy(project)
    identity = profile.get("actors", {}).get(actor, {})
    trusted = (
        (executor != "human" or identity.get("confirmation") == digest(doc))
        and channel in identity.get("channels", [])
        and identity.get("executor") == executor
        and profile.get("builds", {}).get(doc["build"]) == doc["versions"]
    )
    steps = attempt.get("steps", [])
    ids = [s["id"] for s in state["cards"][row["case"]]["steps"]]
    require([s["id"] for s in steps] == ids[: len(steps)], "steps order")
    if attempt["status"] == "passed":
        require(
            len(steps) == len(ids)
            and all(
                s["status"] == "passed" and s.get("observed") and s.get("proof")
                for s in steps
            ),
            "missing_step",
        )
    unknown, confirmed = set(), set()
    for previous in history(project, state, check=attempt["check_id"]):
        prior = previous["doc"]
        if not previous["trusted"] or prior["run_id"] == doc["run_id"]:
            continue
        for obs in prior["attempts"]:
            if key(obs) != key(attempt):
                continue
            if unknown_outcome(obs):
                unknown.add(prior["run_id"])
            elif resolved := confirms(prior, obs):
                confirmed.add(resolved)
    if unresolved := unknown - confirmed:
        require(
            trusted and unresolved == {confirms(doc, attempt)}, "unresolved outcome"
        )
    result = save(project, state, doc, "record:" + actor, trusted=trusted)
    completed = []
    for step in steps:
        if (
            step["status"] != "passed"
            or not step.get("observed")
            or not step.get("proof")
        ):
            break
        completed.append(step["id"])
    return dict(
        result,
        first_unchecked=next(iter(ids[len(completed) :]), None),
        last_observation=next(
            (s["observed"] for s in reversed(steps) if s.get("observed")), None
        ),
        data_state=attempt.get("data_state"),
        cleanup=doc["cleanup"],
        completed=completed,
        unverified=attempt.get("unverified", []),
    )
