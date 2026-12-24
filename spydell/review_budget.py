"""Private operator-owned accounts. No implicit creation on the request path."""

import hashlib
import json
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


class Blocked(ValueError):
    """Only fixed, non-sensitive reasons may reach the caller."""


def require(condition, reason="invalid"):
    if not condition:
        raise Blocked(reason)


def name(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}", value)
    )
    return value


def units(value):
    require(type(value) is int and 0 <= value <= 10**12, "unknown_price")
    return value


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def location(project):
    return Path.home() / ".spydell" / "review" / name(project) / "account.sqlite"


_SCHEMA = """
CREATE TABLE owner(machine TEXT, project TEXT, policy TEXT, installation TEXT);
CREATE TABLE shares(period TEXT, scope TEXT, amount INTEGER, PRIMARY KEY(period, scope));
CREATE TABLE attempts(id TEXT PRIMARY KEY, period TEXT, state TEXT, amount INTEGER,
                      created INTEGER, updated INTEGER);
CREATE TABLE charges(id TEXT, scope TEXT, PRIMARY KEY(id,scope));
CREATE TABLE subjects(id TEXT, subject TEXT, PRIMARY KEY(subject,id));
CREATE TABLE moves(id TEXT PRIMARY KEY, period TEXT, scope TEXT, source TEXT,
                   target TEXT, amount INTEGER, distribution TEXT);
"""


def provision(project, machine):
    """Once per trusted installation, including a zero-share installation."""
    path = location(project)
    require(path.resolve() == path.absolute(), "unsafe_account")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with transaction(path) as db:
        db.executescript(_SCHEMA)
        db.execute(
            "INSERT INTO owner VALUES(?,?,NULL,?)",
            (name(machine), project, installation(path)),
        )
    return path


@contextmanager
def transaction(path):
    for entry in (path.parent, path):
        st = entry.stat()
        require(st.st_uid == os.getuid() and not st.st_mode & 0o077, "unsafe_account")
    require(
        path.resolve() == path.absolute() and path.stat().st_nlink == 1,
        "unsafe_account",
    )
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()


def installation(path):
    stat = path.stat()
    return digest([str(path), stat.st_dev, stat.st_ino])


def _identity(db):
    machine, project, raw, expected = db.execute("SELECT * FROM owner").fetchone()
    path = Path(db.execute("PRAGMA database_list").fetchone()[2])
    require(expected == installation(path), "copied_account")
    return machine, project, raw


def owner(db):
    machine, project, raw = _identity(db)
    require(raw is not None, "no_permission")
    return machine, project, json.loads(raw)


DEFAULT_MAXIMUM = 10_000  # 0.01 USD in micro-USD


def route_defaults(route):
    """Apply the initial cap to new drafts only. Never amend an active policy."""
    result = dict(route)
    result.setdefault("maximum", 0 if result["mode"] == "free" else DEFAULT_MAXIMUM)
    return result


def approve(path, policy):
    """Explicit owner decision, never called from a review or a reader."""
    for route in policy.get("routes", []):
        # Only the name of a credential variable belongs in an operator policy.
        require(not {str(key).lower() for key in route} &
                {"api_key", "key", "secret", "token", "authorization", "password", "headers"},
                "secret")
        if "api_key_env" in route:
            require(isinstance(route["api_key_env"], str)
                    and re.fullmatch(r"[A-Z][A-Z0-9_]*_API_KEY", route["api_key_env"]), "key")
    with transaction(path) as db:
        machine, project, raw = _identity(db)
        old = json.loads(raw) if raw else {}
        require(project == policy["project"] and policy["purpose"] == "review")
        require(units(policy["revision"]) > old.get("revision", 0), "stale_policy")
        period = name(policy["period"])
        start, end = units(policy["start"]), units(policy["end"])
        require(start < end)
        same = old.get("period") == period
        if same:
            require((start, end) == (old["start"], old["end"]))
            require(old["limits"].keys() <= policy["limits"].keys(), "missing_limit")
        elif old:
            require(start >= old["end"], "overlapping_period")
        require("project" in policy["limits"])
        for scope, limit in policy["limits"].items():
            require(
                scope == "project" or scope.startswith("change/") and name(scope[7:])
            )
            shares = {name(k): units(v) for k, v in limit["shares"].items()}
            require(sum(shares.values()) <= units(limit["total"]), "overallocated")
            if same and scope in old["limits"]:
                # Preserve all debits, including exports. A larger allocation
                # is possible only from newly approved or unallocated units.
                previous = old["limits"][scope]["shares"]
                require(
                    all(shares.get(k, -1) >= v for k, v in previous.items()),
                    "use_transfer",
                )
                delta = shares.get(machine, 0) - previous.get(machine, 0)
                count = db.execute(
                    "UPDATE shares SET amount=amount+? WHERE period=? AND scope=?",
                    (delta, period, scope),
                ).rowcount
                require(count == 1, "missing_share")
            else:
                db.execute(
                    "INSERT INTO shares VALUES(?,?,?)",
                    (period, scope, shares.get(machine, 0)),
                )
        db.execute("UPDATE owner SET policy=?", (json.dumps(policy, allow_nan=False),))


def available(db, period, scope):
    row = db.execute(
        "SELECT amount FROM shares WHERE period=? AND scope=?", (period, scope)
    ).fetchone()
    require(row is not None, "missing_share")
    total = db.execute(
        """SELECT coalesce(sum(amount),0) FROM attempts JOIN charges USING(id)
           WHERE period=? AND scope=?""",
        (period, scope),
    ).fetchone()[0]
    return row[0] - total


def entry(db, attempt):
    return db.execute(
        "SELECT state,amount FROM attempts WHERE id=?", (attempt,)
    ).fetchone()


def reserve(db, policy, attempt, changes, maximum):
    period = policy["period"]
    units(maximum)
    scopes = [
        "project",
        *sorted({"change/" + name(c) for c in changes} & policy["limits"].keys()),
    ]
    for scope in scopes:
        require(available(db, period, scope) >= maximum, "budget")
    db.execute(
        "INSERT INTO attempts VALUES(?,?, 'reserved',?,unixepoch(),unixepoch())",
        (attempt, period, maximum),
    )
    # A per-change cap added later in the period must include earlier reservations.
    all_scopes = {"project", *("change/" + name(c) for c in changes)}
    db.executemany(
        "INSERT INTO charges VALUES(?,?)", ((attempt, s) for s in all_scopes)
    )


def start(db, attempt):
    count = db.execute(
        """UPDATE attempts SET state='sent',updated=unixepoch()
                          WHERE id=? AND state='reserved'""",
        (attempt,),
    ).rowcount
    require(count == 1, "not_reserved")


def uncertain(path, attempt):
    with transaction(path) as db:
        owner(db)
        db.execute(
            """UPDATE attempts SET state='unknown',updated=unixepoch()
                      WHERE id=? AND state='sent'""",
            (attempt,),
        )


def settle(path, attempt, amount, status="unavailable"):
    """Settle a known charge. Never free an ambiguous sent attempt by timeout."""
    with transaction(path) as db:
        owner(db)
        state, held = entry(db, attempt)
        if state == status:
            require(units(amount) == held, "conflicting_charge")
            return
        if status == "cancelled":
            require(state == "reserved" and units(amount) == 0, "possibly_sent")
        else:
            require(
                state in {"sent", "unknown"}
                and status
                in {"unavailable", "reviewed", "changes_requested", "partial"}
            )
            require(units(amount) <= held, "conflicting_charge")
        db.execute(
            "UPDATE attempts SET state=?, amount=?, updated=unixepoch() WHERE id=?",
            (status, amount, attempt),
        )


def debit(path, transfer, scope, target, amount):
    """Operator action. The source ledger is the receipt, never a caller's JSON."""
    with transaction(path) as db:
        machine, project, policy = owner(db)
        period = policy["period"]
        require(policy["start"] <= time.time() < policy["end"], "expired")
        limit = policy["limits"][scope]
        require(
            name(target) != machine and target in limit["shares"] and units(amount) > 0
        )
        receipt = (
            name(transfer),
            period,
            scope,
            machine,
            target,
            amount,
            digest([project, limit]),
        )
        prior = db.execute("SELECT * FROM moves WHERE id=?", (transfer,)).fetchone()
        if prior:
            require(prior == receipt, "conflicting_transfer")
            return
        require(available(db, period, scope) >= amount, "budget")
        db.execute(
            "UPDATE shares SET amount=amount-? WHERE period=? AND scope=?",
            (amount, period, scope),
        )
        db.execute("INSERT INTO moves VALUES(?,?,?,?,?,?,?)", receipt)


def credit(path, transfer, trusted_source):
    """Apply a confirmed export once. Operator authenticates the source ledger."""
    with transaction(trusted_source) as db:
        source, project = db.execute("SELECT machine,project FROM owner").fetchone()
        receipt = db.execute(
            "SELECT * FROM moves WHERE id=?", (name(transfer),)
        ).fetchone()
        require(receipt and receipt[3] == source, "unconfirmed_transfer")
    with transaction(path) as db:
        machine, destination, policy = owner(db)
        _, period, scope, _, target, amount, distribution = receipt
        require(
            machine == target and project == destination and policy["period"] == period
        )
        require(
            distribution == digest([project, policy["limits"][scope]]),
            "distribution_changed",
        )
        prior = db.execute("SELECT * FROM moves WHERE id=?", (transfer,)).fetchone()
        if prior:
            require(prior == receipt, "conflicting_transfer")
            return
        db.execute("INSERT INTO moves VALUES(?,?,?,?,?,?,?)", receipt)
        count = db.execute(
            "UPDATE shares SET amount=amount+? WHERE period=? AND scope=?",
            (units(amount), period, scope),
        ).rowcount
        require(count == 1, "missing_share")
