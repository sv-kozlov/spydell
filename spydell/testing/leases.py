"""One local reservation per request, including after a client disconnects."""

import json
import os
import fcntl
import atexit
import time
from uuid import uuid4

from ..storage import project_lock
from .history import database, policy, home
from .plan import digest
from .schema import require


def workspace(project, change):
    return digest([str(project.root), str(project.planning), project.store, change])


_owners = {}


def _owner(project):
    key = (home(project), os.getpid())
    if key not in _owners:
        path = key[0] / ("process-" + uuid4().hex)
        handle = path.open("xb")
        fcntl.flock(handle, fcntl.LOCK_EX)
        _owners[key] = handle
        atexit.register(handle.close)
        atexit.register(path.unlink, missing_ok=True)
    return _owners[key].name


def _observed(item):
    if item["state"] in ("starting", "running", "reserved"):
        try:
            with open(item["owner"], "rb") as handle:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return item
        except FileNotFoundError:
            pass
        item["state"] = "outcome_unknown"
    return item


def _has_requests(db):
    return (
        db is not None
        and db.execute("SELECT 1 FROM sqlite_master WHERE name='requests'").fetchone()
    )


def pending_runs(project, state, build):
    """Include unresolved requests even before their delivery reaches history."""
    with database(project) as db:
        if not _has_requests(db):
            return []
        rows = db.execute(
            """SELECT json_extract(data,'$.run_id') AS run_id,
                      json_extract(data,'$.state') AS state,
                      json_extract(data,'$.owner') AS owner,
                      json_extract(data,'$.cleanup') AS cleanup
               FROM requests WHERE area=? AND json_extract(data,'$.build')=?
                 AND json_extract(data,'$.revision')=? AND json_extract(data,'$.cleanup')!='passed'
               ORDER BY rowid""",
            (workspace(project, state["change"]), build, state["revision"]),
        ).fetchall()
    return [
        dict(
            run_id=row["run_id"],
            command=_observed(dict(row))["state"],
            cleanup=row["cleanup"],
        )
        for row in rows
    ]


def lookup(project, args):
    with database(project) as db:
        if not _has_requests(db):
            return None
        row = db.execute(
            "SELECT data FROM requests WHERE area=? AND request=?",
            (workspace(project, args["change"]), args["request_id"]),
        ).fetchone()
    if not row:
        return None
    return _observed(json.loads(row[0]))


def previous(project, args):
    item = lookup(project, args)
    if item and digest(args) != item["intent"]:
        raise ValueError("request_conflict")
    return item


def reserve(project, args, resources):
    area = workspace(project, args["change"])
    request = args["request_id"]
    # Serialize new reservations with publication, never the adapter itself.
    with project_lock(project.planning), database(project, True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS requests(area TEXT, request TEXT, data TEXT,
                    PRIMARY KEY(area,request))""")
        db.execute(
            "CREATE TABLE IF NOT EXISTS leases(resource TEXT PRIMARY KEY,lease TEXT)"
        )
        row = db.execute(
            "SELECT data FROM requests WHERE area=? AND request=?", (area, request)
        ).fetchone()
        if row:
            item = json.loads(row[0])
            require(item["intent"] == digest(args), "request_conflict")
            observed = _observed(item)
            if observed["state"] == "outcome_unknown":
                db.execute(
                    "UPDATE requests SET data=? WHERE area=? AND request=?",
                    (json.dumps(observed), area, request),
                )
            return dict(observed, replayed=True)
        item = dict(
            change=args["change"],
            request_id=request,
            run_id=uuid4().hex,
            intent=digest(args),
            lease=uuid4().hex,
            version=1,
            build=args["build"],
            revision=args["revision"],
            pid=os.getpid(),
            owner=str(_owner(project)),
            state="reserved",
            cleanup="pending",
            created=time.time(),
            resources=sorted(set(resources)),
        )
        for key in item["resources"]:
            if not db.execute(
                "INSERT OR IGNORE INTO leases VALUES(?,?)", (key, item["lease"])
            ).rowcount:
                raise ValueError("resource_busy")
        db.execute(
            "INSERT INTO requests VALUES(?,?,?)", (area, request, json.dumps(item))
        )
        return item


def transition(project, item, state, cleanup, **details):
    key = (workspace(project, item["change"]), item["request_id"])
    with database(project, True) as db:
        row = db.execute(
            "SELECT data FROM requests WHERE area=? AND request=?", key
        ).fetchone()
        old = json.loads(row[0])
        require(
            old["version"] == item["version"] and old["lease"] == item["lease"],
            "stale_lease",
        )
        current = dict(old, **details)
        current.update(
            state=state,
            cleanup=cleanup,
            version=old["version"] + 1,
            updated=time.time(),
        )
        if state in ("completed", "failed", "cancelled") and cleanup == "passed":
            count = db.execute(
                "DELETE FROM leases WHERE lease=?", (old["lease"],)
            ).rowcount
            require(count == len(old["resources"]), "stale_lease")
        db.execute(
            "UPDATE requests SET data=? WHERE area=? AND request=?",
            (json.dumps(current), *key),
        )
        return current


def recover(project, args, channel):
    item = lookup(project, args)
    require(item, "request_not_found")
    if args["operation"] == "status":
        return item
    permissions = policy(project).get("reconcile", {}).get(args["actor"], [])
    require(
        isinstance(permissions, list) and channel in permissions,
        "reconcile_denied",
    )
    require(
        item["lease"] == args["lease"] and item["version"] == args["version"],
        "stale_lease",
    )
    require(item["state"] in ("outcome_unknown", "cleanup_failed"), "not_recoverable")
    require(
        args["outcome"] in ("completed", "failed", "cancelled")
        and args["cleanup"] == "passed",
        "unsafe_cleanup",
    )
    return transition(
        project,
        item,
        args["outcome"],
        "passed",
        actor=args["actor"],
        proof=args["proof"],
    )
