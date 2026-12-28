"""Append-only observations. A delivery is not another execution."""

from contextlib import contextmanager, closing
import json
import os
from pathlib import Path
import sqlite3

from ..formats import decode_json
from .plan import digest
from .schema import fields, require
from .store import local


def home(project):
    raw = (
        os.environ.get("SPYDELL_TEST_HOME")
        or Path.home() / ".local/state/spydell/testing"
    )
    folder = Path(raw).absolute()
    if folder.resolve() != folder or any(
        folder.is_relative_to(r) for r in (project.root, project.planning)
    ):
        raise ValueError("state_outside_project_required")
    if folder.exists() and (
        folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077
    ):
        raise ValueError("private_testing_home_required")
    return folder


def policy(project):
    file = local(home(project), "policy.json")
    if not file.is_file():
        return {}
    if file.stat().st_uid != os.getuid() or file.stat().st_mode & 0o077:
        raise ValueError("private_policy_required")
    data = decode_json(file.read_text())
    return data.get("projects", {}).get(str(project.root), {})


def scope(project, state):
    return digest(
        [
            str(project.root),
            str(project.planning),
            project.store,
            state["project"],
            state["change"],
        ]
    )


@contextmanager
def database(project, write=False):
    folder = home(project)
    file = local(folder, "history.sqlite")
    if not write and not file.exists():
        yield None
        return
    if write:
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    with closing(
        sqlite3.connect(
            file.as_uri() + ("?mode=rwc" if write else "?mode=ro"), uri=True
        )
    ) as db:
        db.row_factory = sqlite3.Row
        if write:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS deliveries(
                scope TEXT, run TEXT, hash TEXT, source TEXT, trusted INTEGER, data TEXT,
                PRIMARY KEY(scope, run, hash, source))""")
            db.execute("""CREATE TABLE IF NOT EXISTS checked_variants(
                   scope TEXT, check_id TEXT, environment TEXT, stage TEXT, build TEXT,
                   PRIMARY KEY(scope,check_id,environment,stage,build))""")
            db.execute("""CREATE INDEX IF NOT EXISTS deliveries_build
                          ON deliveries(scope,json_extract(data,'$.build'),run)""")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise


STATES = {
    "passed",
    "blocked",
    "failed",
    "missing",
    "skipped",
    "interrupted",
    "outcome_unknown",
    "error",
}


def validate_run(doc):
    required = (
        "schema project change run_id revision build versions command cleanup attempts"
    )
    fields(
        doc,
        "run",
        required,
        "request_id previous actor source started finished",
        texts="project change run_id revision build cleanup",
    )
    require(doc["schema"] == "spydell.run/v1", "run.schema")
    require(isinstance(doc["versions"], dict), "versions")
    require(
        isinstance(doc["command"], dict)
        and isinstance(doc["command"].get("status"), str),
        "command",
    )
    require(isinstance(doc["attempts"], list), "attempts")
    seen = set()
    for a in doc["attempts"]:
        keys = (
            "attempt_id execution_id check_id environment stage method executor status"
        )
        fields(
            a,
            "attempt",
            keys,
            "case_revision steps proof observed actor adapter test participants effect contract substitutes provider_state metrics reason channel data_state hypothesis unverified actual parameters real defect",
            texts=keys,
        )
        require(
            a["status"] in STATES and a["executor"] in ("human", "agent", "runner"),
            "status/executor",
        )
        require(a["attempt_id"] not in seen, "duplicate attempt")
        seen.add(a["attempt_id"])
        step_ids = set()
        require(isinstance(a.get("steps", []), list), "steps")
        for step in a.get("steps", []):
            fields(
                step,
                "steps",
                "id status",
                "proof observed reason channel defect",
                texts="id status",
            )
            require(step["id"] not in step_ids and step["status"] in STATES, "steps")
            step_ids.add(step["id"])
    digest(doc)


def save(project, state, doc, source, *, trusted=False):
    validate_run(doc)
    for k in ("project", "change"):
        require(doc[k] == state[k], k)
    doc = dict(doc, attempts=sorted(doc["attempts"], key=lambda a: a["attempt_id"]))
    key = scope(project, state)
    rid = doc["run_id"]
    fingerprint = digest(doc)
    with database(project, True) as db:
        old = db.execute(
            "SELECT DISTINCT hash FROM deliveries WHERE scope=? AND run=?", (key, rid)
        ).fetchall()
        hashes = {r[0] for r in old}
        if trusted:
            db.executemany(
                "INSERT OR IGNORE INTO checked_variants VALUES(?,?,?,?,?)",
                (
                    (key, a["check_id"], a["environment"], a["stage"], doc["build"])
                    for a in doc["attempts"]
                ),
            )
        db.execute(
            """INSERT INTO deliveries VALUES(?,?,?,?,?,?) ON CONFLICT(scope,run,hash,source)
               DO UPDATE SET trusted=max(trusted, excluded.trusted)""",
            (
                key,
                rid,
                fingerprint,
                source,
                trusted,
                json.dumps(doc, ensure_ascii=False),
            ),
        )
    conflict = bool(hashes - {fingerprint})
    return dict(
        result="conflict" if conflict else "duplicate" if hashes else "stored",
        trusted=trusted and not conflict,
        run_id=rid,
        attempts=len(doc["attempts"]),
        digests=sorted(hashes | {fingerprint}),
    )


def mark_other_builds(project, state, summary, build):
    """Distinguish a missing variant from one seen only in a different build."""
    missing = [r for r in summary["obligations"] if r["reason"] == "no_attempt"]
    if not missing:
        return
    with database(project) as db:
        if (
            db is None
            or not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='checked_variants'"
            ).fetchone()
        ):
            return
        key = scope(project, state)
        for row in missing:
            if db.execute(
                """SELECT 1 FROM checked_variants
                WHERE scope=? AND check_id=? AND environment=? AND stage=? AND build!=? LIMIT 1""",
                (key, row["check_id"], row["environment"], row["stage"], build),
            ).fetchone():
                row["reason"] = "wrong_build"


def history(project, state, *builds, check=None, run_id=None):
    with database(project) as db:
        if db is None:
            return []
        key = scope(project, state)
        where, values = "scope=?", [key]
        if run_id is not None:
            where += " AND run=?"
            values.append(run_id)
        elif builds or check:
            # Fetch all conflicting deliveries for every matching run, even across builds.
            where += " AND run IN (SELECT run FROM deliveries WHERE scope=?"
            values.append(key)
            if builds:
                placeholders = ",".join("?" for _ in builds)
                where += f" AND json_extract(data,'$.build') IN ({placeholders})"
                values.extend(builds)
            checks = (
                [check]
                if check
                else sorted({r["check_id"] for r in state["obligations"]})
            )
            where += """ AND (EXISTS (SELECT 1 FROM json_each(data,'$.attempts') AS a
                WHERE json_extract(a.value,'$.check_id') IN (SELECT value FROM json_each(?)))"""
            values.append(json.dumps(checks))
            if builds:
                # An unfinished command on this plan still blocks acceptance.
                where += """ OR (trusted=1 AND json_extract(data,'$.revision')=? AND
                    (json_extract(data,'$.cleanup')!='passed' OR
                     json_extract(data,'$.command.status')!='completed' OR
                     json_extract(data,'$.command.exit')!=0))"""
                values.append(state["revision"])
            where += "))"
        rows = db.execute(
            f"""SELECT run,hash,data,max(trusted) as approved, json_group_array(source) as sources,
               json_group_array(source) FILTER (WHERE trusted=1) as trusted_sources FROM deliveries
           WHERE {where} GROUP BY run,hash ORDER BY min(rowid)""",
            values,
        ).fetchall()
        return [
            dict(
                doc=decode_json(r["data"]),
                digest=r["hash"],
                trusted=bool(r["approved"]),
                sources=sorted(decode_json(r["sources"])),
                trusted_sources=sorted(decode_json(r["trusted_sources"])),
            )
            for r in rows
        ]


def ingest(project, state, args):
    source = args["source"]
    path = local(project.root, args["path"])
    require(path.is_file() and path.stat().st_size <= 8_000_000, "report_size")
    data = path.read_text()
    profile = policy(project)
    fmt = args.get("format", "run")
    if fmt == "run":
        doc = decode_json(data)
    elif fmt in ("named", "junit"):
        from .importers import normalize

        doc = normalize(
            state, args, data, profile.get("receipts", {}).get(args.get("run_id"), {})
        )
    else:
        raise ValueError("unknown report format")
    if not isinstance(doc, dict):
        raise ValueError("invalid run")
    identified = bool(doc.get("run_id"))
    if not identified:
        doc["run_id"] = "diagnostic"
        validate_run(doc)
        doc["attempts"].sort(key=lambda a: a["attempt_id"])
        doc["run_id"] = "diagnostic-" + digest(doc)[7:]
    validate_run(doc)
    require(doc["build"] == args["build"], "build")
    # The caller cannot declare its own trust or mint an independent execution.
    trusted = (
        identified
        and not any(a["executor"] == "human" for a in doc["attempts"])
        and profile.get("sources", {}).get(source, {}).get(args["path"]) == digest(doc)
        and profile.get("builds", {}).get(doc["build"]) == doc["versions"]
    )
    return save(
        project, state, doc, "import:" + source + ":" + args["path"], trusted=trusted
    )
