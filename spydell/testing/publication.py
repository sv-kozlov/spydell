"""A portable selection of facts. No background writes, commits or network access."""

from contextlib import nullcontext
import hashlib
import json
import os
from uuid import uuid4

from ..formats import decode_json
from ..readiness import document_digest
from ..storage import _atomic, _sync, project_lock
from ..task_files import files as task_files
from .contracts import public_facts
from .evidence import summarize, execution_parameters
from .history import history
from .leases import pending_runs
from .plan import digest
from .schema import require
from .store import local, load


def snapshot(state, directory, *, tracked=None):
    if tracked is None:
        tracked = sorted(
            path.relative_to(directory).as_posix()
            for path in task_files(directory.parents[2], state["change"], directory)
        )
    documents = document_digest(directory, set(tracked))
    return {
        "obligations": state["obligations"],
        **state["plan"],
        "tracked_tasks": tracked,
        "document_digest": digest([state["revision"], tracked, documents]),
        "catalog_slice": state["catalog_slice"],
    }


def _ref(value):
    return (
        "artifact:" + digest(value)[7:]
        if isinstance(value, str) and value.strip()
        else ""
    )


def cleaned(run, parameters=None, catalog=None):
    doc = run["doc"]
    require(
        all(isinstance(v, str) for v in doc["versions"].values()), "invalid versions"
    )
    require(type(doc["command"].get("exit", 0)) is int, "invalid command exit")
    if "previous" in doc:
        require(isinstance(doc["previous"], str), "invalid previous")
    public = {
        k: doc[k]
        for k in (
            "schema",
            "project",
            "change",
            "build",
            "versions",
            "revision",
            "cleanup",
            "run_id",
        )
    }
    if "previous" in doc:
        public["previous"] = doc["previous"]
    public["command"] = {
        k: v for k, v in doc["command"].items() if k in ("status", "exit")
    }
    attempts, sources = [], []
    for a in doc["attempts"]:
        item = {
            k: v
            for k, v in a.items()
            if not (k in ("test", "case_revision") and v is None)
            and k
            in (
                "attempt_id execution_id check_id environment stage method executor status case_revision "
                "adapter test channel real"
            ).split()
        }
        require(
            all(type(v) is (bool if k == "real" else str) for k, v in item.items()),
            "invalid attempt",
        )
        for observation in (a, *a.get("steps", [])):
            if "channel" in observation:
                require(
                    observation["channel"] in ("cli", "browser", "api", "ui", "event"),
                    "invalid channel",
                )
        if a.get("data_state") in ("unknown", "confirmed"):
            item["data_state"] = a["data_state"]
        if "parameters" in a:
            expected = execution_parameters((parameters or {}).get(a["check_id"], {}))
            item["parameters"] = (
                expected
                if expected == a["parameters"]
                else {"redacted": digest(a["parameters"])}
            )
        if "actor" in a:
            item["actor"] = "actor-" + digest(a["actor"])[7:19]
            if "record:" + a["actor"] in run["trusted_sources"]:
                sources.append("record:" + item["actor"])
        for k in ("reason", "observed", "proof"):
            if k in a:
                item[k] = _ref(a[k])
        for k in (
            "metrics",
            "contract",
            "participants",
            "substitutes",
            "provider_state",
            "effect",
        ):
            if k in a:
                item[k] = "artifact:" + digest(a[k])[7:]
        check = (parameters or {}).get(a["check_id"], {})
        if catalog:
            item.update(public_facts(catalog, check, doc["versions"], a))
        if "provider_state" in a:
            item["provider_state"] = _ref(a["provider_state"])
        if "steps" in a:
            item["steps"] = [
                {
                    k: v if k in ("id", "status", "channel") else _ref(v)
                    for k, v in step.items()
                    if k in ("id", "status", "channel", "observed", "proof", "reason")
                }
                for step in a["steps"]
            ]
        attempts.append(item)
    public["attempts"] = attempts
    return dict(
        doc=public,
        digest=digest(public),
        sources=sources or ["published"],
        trusted=run["trusted"],
        trusted_sources=sources,
    )


def portable(state, runs, args, directory):
    selected = decode_json(args["selection"])
    result = summarize(state, runs, args["build"], selected)
    require(
        selected and len(selected) == len(state["obligations"]), "selection.incomplete"
    )
    chosen = {(c["run_id"], c["attempt_id"]) for c in selected}
    retained = chosen | {
        (a["run_id"], a["attempt_id"])
        for row in result["obligations"]
        for a in row["attempts"]
        if a["status"] != "passed" or a.get("confirms")
    }
    eligible = [
        r
        for r in runs
        if r["doc"]["revision"] == state["revision"]
        and r["doc"]["build"] == args["build"]
    ]
    available = set()
    included = []
    for run in eligible:
        doc = run["doc"]
        attempts = []
        for a in doc["attempts"]:
            identity = doc["run_id"], a["attempt_id"]
            available.add(identity)
            if identity in retained:
                attempts.append(a)
        if (
            attempts
            or doc["cleanup"] != "passed"
            or doc["command"].get("exit") != 0
            or doc["command"]["status"] != "completed"
        ):
            included.append(dict(run, doc=dict(doc, attempts=attempts)))
    require(chosen <= available, "selection")
    versions = [r["doc"]["versions"] for r in included if r["trusted"]]
    require(versions and all(v == versions[0] for v in versions), "build_versions")
    packet = dict(
        schema="spydell.acceptance/v2",
        project=state["project"],
        change=state["change"],
        revision=state["revision"],
        build=args["build"],
        versions=versions[0],
        plan=snapshot(state, directory),
        cases={digest(c): c for c in state["cards"].values()},
        runs=[cleaned(r, state["plan"]["checks"], state["catalog"]) for r in included],
        selection=selected,
        delivery_ids=sorted(
            digest(
                [
                    a["check_id"],
                    a["stage"],
                    a["environment"],
                    r["doc"]["run_id"],
                    a["attempt_id"],
                ]
            )
            for r in eligible
            for a in r["doc"]["attempts"]
            if a["status"] == "passed"
            and (r["doc"]["run_id"], a["attempt_id"]) not in retained
        ),
        findings=[],
        decisions=[],
    )
    replay = summarize(state, packet["runs"], args["build"], selected)
    require(
        [a["status"] for a in result["obligations"]]
        == [a["status"] for a in replay["obligations"]]
        and result["complete"] == replay["complete"],
        "publication_mismatch",
    )
    return packet, replay


def publish(project, args, write=False):
    with project_lock(project.planning) if write else nullcontext():
        state = load(project, args["change"])
        require(
            state["mode"] == "v2" and args["revision"] == state["revision"],
            "revision_mismatch",
        )
        path = local(
            project.planning,
            "openspec/changes/" + args["change"] + "/acceptance/results.json",
        )
        old = path.read_bytes() if path.exists() else None
        if old is not None:
            current = decode_json(old.decode())
            require(
                all(current.get(k) == state[k] for k in ("project", "change")),
                "publication_conflict",
            )
        from .opinions import notes, check_notes

        review = notes(project, args)
        require(not pending_runs(project, state, args["build"]), "unclosed_run")
        runs = history(project, state, args["build"])
        expected = digest(
            [
                hashlib.sha256(old).hexdigest() if old is not None else None,
                args["revision"],
                args["build"],
                args["selection"],
                digest(runs),
                review,
            ]
        )
        if write:
            require(args["expected"] == expected, "publication_conflict")
        packet, result = portable(state, runs, args, path.parents[1])
        packet.update(review)
        check_notes(packet, result)
        raw = (
            json.dumps(packet, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode()
        if write:
            require(
                review == notes(project, args)
                and not pending_runs(project, state, args["build"])
                and digest(history(project, state, args["build"])) == digest(runs)
                and load(project, args["change"])["revision"] == state["revision"],
                "publication_conflict",
            )
            slot = path.parent / (".publish-" + uuid4().hex)
            if old is None:
                with slot.open("xb") as file:
                    file.write(raw)
                    file.flush()
                    os.fsync(file.fileno())
                try:
                    os.link(slot, path)
                finally:
                    slot.unlink()
            else:
                _atomic(path, old, raw, slot)
                slot.unlink()
            _sync(path.parent)
        return dict(
            operation="publish",
            written=write,
            expected=expected,
            digest=digest(packet),
            counts=result["counts"],
            removed=["raw logs", "observations", "local paths", "actor names"],
            preview=None if write else packet,
        )
