"""One local reconciliation cycle. Only explicit sync/forget persist data."""

import fcntl
import json
import os
import resource
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import sources
from .observations import normalize, require, summary
from .sources import signature

LIMIT = 64 * 1024 * 1024
OUTPUT = "experience-summary/v1"


# An older checkpoint may contain events normalized by different import rules.
PARSER_VERSION = 6


def state_path(root, state):
    directory = Path(state).expanduser().absolute()
    if directory.is_symlink() or directory.resolve().is_relative_to(root):
        raise ValueError("Хранилище должно быть вне проекта")
    if directory.exists() and (
        not directory.is_dir()
        or directory.stat().st_uid != os.getuid()
        or directory.stat().st_mode & 0o077
    ):
        raise ValueError("Нужен собственный закрытый каталог с правами 0700")
    return directory / (sources.fingerprint(str(root)) + ".json")


@contextmanager
def locked(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(
        path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
    )
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def load(path):
    if path.is_symlink():
        raise ValueError("invalid state")
    if not path.exists():
        return {
            "version": 1,
            "project": path.stem,
            "inputs": {},
            "removed": [],
            "pending": [],
        }
    if signature(path)[2] > LIMIT:
        raise ValueError("state too large")
    state = sources.decode(path.read_bytes())
    require(state.get("project") == path.stem and state.get("version") == 1)
    return state


def save(path, state):
    blob = json.dumps(state, separators=(",", ":"), allow_nan=False).encode()
    if len(blob) > LIMIT:
        raise ValueError("state too large")
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".next-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(blob)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(name).unlink(missing_ok=True)
    return len(blob)


def exception(code, key, since, auto=True):
    return {
        "code": code,
        "key": key,
        "since": since,
        "retry": auto,
        "next": "next_cycle"
        if code == "deferred"
        else "source_changed"
        if auto
        else "operator",
        "owner": "observer" if auto else "operator",
        "required": code,
        "decision_required": not auto,
    }


def read_source(root, path, stamp):
    raw = sources.read(path)
    if signature(path) != stamp:
        raise OSError("changed")
    rows, tail = sources.parse(raw)
    derived = (OUTPUT, "experience-inspect/v1", "experience-comparison/v1")
    if rows:
        rows = [r for r in rows if r.get("schema") not in derived]
        if not rows and not tail:
            return None
    if not tail and not rows:
        raise ValueError("empty")
    if sources.kind(rows) in ("sessions_archive", "sessions", "cycle", "trials"):
        from .replay import compare_export

        return {
            "stamp": stamp,
            "version": sources.digest(raw),
            "offset": len(raw) if not tail else raw.rfind(b"\n") + 1,
            "comparison": compare_export(root, rows, tail),
            "events": [],
            "tail": tail,
        }
    events = normalize(rows, root) if rows else []
    return {
        "stamp": stamp,
        "version": sources.digest(raw),
        "events": events,
        "tail": tail,
        "offset": len(raw) if not tail else raw.rfind(b"\n") + 1,
    }


def snapshot(root, path, is_series):
    if not is_series or path.is_file():
        stamp = signature(path)
        return stamp, stamp[2], [path]
    from .replay import series_paths

    paths = series_paths(path)
    stamps = {
        sources.fingerprint(str(p.relative_to(root))): signature(p) for p in paths
    }
    return stamps, sum(stamp[2] for stamp in stamps.values()), paths


def read_series(root, path, stamp, paths):
    from .replay import compare_files

    comparison = compare_files(root, paths, retry_io=True)
    if snapshot(root, path, True)[0] != stamp:
        raise OSError("series changed")
    return {
        "stamp": stamp,
        "comparison": comparison,
        "events": [],
        "tail": False,
        "version": sources.fingerprint(comparison["files"]),
        "offset": sum(info[2] for info in stamp.values()),
    }


def check_plans(state, comparisons):
    """Retain the first unambiguous digest per named series, including across --full."""
    plans = state.get("plans", {}).copy()
    observed = {}
    for key, comparison in comparisons.items():
        series = comparison.get("series")
        if series and comparison.get("method"):
            observed.setdefault(series, {}).setdefault(
                comparison["plan_digest"], []
            ).append(key)
    for series, versions in observed.items():
        saved = plans.get(series)
        if saved is None and len(versions) == 1:
            saved = {"digest": next(iter(versions)), "paths": []}
        for digest, paths in versions.items():
            if saved and saved["digest"] == digest:
                plans[series] = dict(
                    saved, paths=sorted(set(saved["paths"]) | set(paths))
                )
                continue
            for key in paths:
                report = comparisons[key]
                comparisons[key] = dict(
                    report,
                    assessment="partial",
                    issues=sorted({*report["issues"], "plan_changed"}),
                    groups=[dict(group, decision=None) for group in report["groups"]],
                )
    state["plans"] = plans


def reconcile(
    root,
    state,
    files,
    now,
    max_files,
    max_bytes,
    max_ms,
    full,
    series=(),
    interval=3600,
):
    if not (files or series) or min(max_files, max_bytes, max_ms) < 1:
        raise ValueError("Нужны источники и положительные лимиты")
    start = time.monotonic()
    wanted = {sources.fingerprint(str(Path(name))): name for name in files or ()}
    directories = {sources.fingerprint(str(Path(name))): name for name in series}
    require(not wanted.keys() & directories.keys())
    wanted.update(directories)
    if state.get("parser") != PARSER_VERSION:
        state.update(
            excluded=sorted(set(state.get("excluded", [])) | state["inputs"].keys()),
            inputs={},
            pending=[],
            skipped={},
            parser=PARSER_VERSION,
        )
    skipped = {}
    prior_skips = state.get("skipped", {})
    previous = state["inputs"]
    current, problems = {}, []
    seen = {
        (issue["code"], issue["key"]): issue["since"]
        for issue in state.get("exceptions", [])
    }

    def gap(code, key, auto=True):
        problems.append(exception(code, key, seen.get((code, key), now), auto))

    read_bytes = scans = hits = ignored = 0
    pending = []
    full = full and not state["pending"]
    order = list(dict.fromkeys(state["pending"] + sorted(wanted)))
    for key in order:
        if key not in wanted:
            continue
        if key in state["removed"]:
            gap("removed", key, False)
            continue
        stamp = None
        is_series = key in directories
        old_skip = prior_skips.get(key, {})
        if old_skip.get("series") != is_series:
            old_skip = {}
        try:
            path = sources.source_path(root, wanted[key])
            stamp, size, paths = snapshot(root, path, is_series)
            count = len(paths)
            if (
                is_series
                and isinstance(stamp, dict)
                and set(stamp).intersection(state["removed"])
            ):
                gap("removed", key, False)
                continue
            if size > min(max_bytes, sources.MAX_BYTES) or count > max_files:
                gap("oversize", key, False)
                continue
            old = previous.get(key)
            if not full and old_skip.get("stamp") == stamp:
                code = old_skip["code"]
                if not old_skip.get("retry_at") or now < old_skip["retry_at"]:
                    skipped[key] = old_skip
                    if code == "derived":
                        ignored += 1
                    else:
                        gap(
                            code,
                            key,
                            code == "invalid_source" or bool(old_skip.get("retry_at")),
                        )
                    continue
            if old and stamp == old["stamp"] and not full:
                record = old
                hits += count
            else:
                if (
                    scans + count > max_files
                    or read_bytes + size > max_bytes
                    or (scans and (time.monotonic() - start) * 1000 >= max_ms)
                ):
                    pending.append(key)
                    gap("deferred", key)
                    continue
                scans += count
                read_bytes += size
                record = (
                    read_series(root, path, stamp, paths)
                    if is_series and isinstance(stamp, dict)
                    else read_source(root, path, stamp)
                )
                if record is None:
                    skipped[key] = {"code": "derived", "stamp": stamp}
                    ignored += 1
                    continue
            # A cached ledger must meet the same --series contract as a fresh read.
            if is_series:
                require("comparison" in record)
            current[key] = record
            if record["tail"]:
                gap("partial_tail", key)
        except PermissionError:
            skipped[key] = {"code": "access_denied", "stamp": stamp}
            gap("access_denied", key, False)
        except OSError:
            # Missing input is checked by stat. Retry transient reads at most twice.
            attempts = (
                old_skip.get("attempts", 0)
                if not full and old_skip.get("stamp") == stamp
                else 0
            ) + 1
            retry_at = now + interval if attempts < 3 else None
            if stamp is not None:
                skipped[key] = {
                    "code": "unavailable",
                    "stamp": stamp,
                    "attempts": attempts,
                    "retry_at": retry_at,
                }
            gap("unavailable", key, stamp is None or bool(retry_at))
        except (
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
            AttributeError,
            OverflowError,
        ):
            skipped[key] = {"code": "invalid_source", "stamp": stamp}
            gap("invalid_source", key)
    for key, entry in skipped.items():
        entry["series"] = key in directories
    state["skipped"] = skipped
    # Series never contribute to the independent call ledger. Removing one is
    # a coverage change for comparisons, not evidence that a call was lost.
    previous_files = {k for k, v in previous.items() if "comparison" not in v}
    excluded = (
        (set(state.get("excluded", [])) | previous_files)
        - wanted.keys()
        - set(state["removed"])
    )
    state["excluded"] = sorted(excluded)
    for key in excluded:
        gap("outside_scope", key, False)
    state.update(inputs=current, pending=pending)
    result = summary(e for r in current.values() for e in r["events"])
    result["comparisons"] = {
        k: r["comparison"] for k, r in current.items() if "comparison" in r
    }
    check_plans(state, result["comparisons"])
    for key, comparison in result["comparisons"].items():
        for issue in comparison["issues"]:
            if issue != "quality_failed":
                gap("series_" + issue, key, issue != "plan_changed")
    for problem in result.pop("gaps"):
        gap(problem["code"], sources.fingerprint(problem["key"]))
    # An unreadable input file could contain missing or conflicting call records.
    if any(
        p["code"]
        in {
            "partial_tail",
            "invalid_source",
            "unavailable",
            "access_denied",
            "deferred",
            "oversize",
            "outside_scope",
            "removed",
        }
        for p in problems
        if p["key"] not in directories
    ):
        for job in result["jobs"].values():
            job["total"] = None
    problems.sort(key=lambda i: (i["code"], i["key"]))
    for problem in problems:
        info = skipped.get(problem["key"], {})
        if info.get("retry_at"):
            problem.update(
                next="scheduled_retry",
                retry_at=info["retry_at"],
                attempts=info["attempts"],
            )
    state["exceptions"] = problems
    scope = {
        k: {"version": r["version"], "offset": r["offset"]}
        for k, r in sorted(current.items())
    }
    # Byte-level checkpoints change on duplicate delivery. Only the semantic
    # result, scope membership and issues should wake downstream automation.
    comparisons = {
        k: {field: v for field, v in c.items() if field != "files"}
        for k, c in result["comparisons"].items()
    }
    token = sources.fingerprint(
        [
            dict(result, comparisons=comparisons),
            sorted(scope),
            [(p["code"], p["key"], p["retry"]) for p in problems],
        ]
    )
    changed = token != state.get("token")
    state["token"] = token
    metrics = {
        "scanned": scans,
        "reused": hits,
        "ignored": ignored,
        "deferred": len(pending),
        "read_bytes": read_bytes,
        "sources": len(wanted),
        "changed": sum(
            previous.get(k) != current.get(k) for k in current.keys() | previous.keys()
        ),
    }
    return dict(
        cycle="partial" if problems else "updated" if changed else "unchanged",
        schema=OUTPUT,
        project=state["project"],
        version=token,
        scope=scope,
        command="ok",
        assessment="partial" if problems else "observed",
        changed=changed,
        exceptions=problems,
        metrics=metrics,
        authorized=False,
        **result,
    )


def status(path, now, interval):
    state = load(path)
    pulse = load(path.with_suffix(".heartbeat"))
    last = pulse.get("finished", state.get("finished"))
    start = pulse.get("started", state.get("started"))
    scheduled = interval is not None or pulse.get("trigger") in ("schedule", "event")
    interval = interval or pulse.get("interval", state.get("interval", 3600))
    reference = last if last is not None else start
    due = reference + interval if reference is not None and scheduled else None
    health = "never" if last is None else "current"
    if start is not None and (last is None or start > last):
        health = "unfinished"
    if due is not None and now > due:
        health = "overdue"
    pending = [
        e["since"] for e in state.get("exceptions", []) if e["code"] == "deferred"
    ]
    return {
        "schema": OUTPUT,
        "project": path.stem,
        "health": health,
        "last_finish": last,
        "stalled": any(
            e["retry"] and now - e["since"] > interval
            for e in state.get("exceptions", [])
        ),
        "next_due": due,
        "last_start": start,
        "pending_age_seconds": max(0, now - min(pending)) if pending else 0,
        "sources": {
            k: {"version": v["version"], "offset": v["offset"]}
            for k, v in state["inputs"].items()
        },
        "last_progress": state.get("progress"),
        "version": state.get("token"),
        "pending": len(state["pending"]),
        "exceptions": state.get("exceptions", []),
        "authorized": False,
    }


def run(
    root, action, state=None, files=None, interval=3600, trigger="manual", **options
):
    now = time.time()
    start, cpu = time.monotonic(), time.process_time()
    require((action == "status" and interval is None) or interval > 0)
    if action == "preview":
        data = {
            "inputs": {},
            "pending": [],
            "removed": [],
            "project": sources.fingerprint(str(root)),
        }
        report = reconcile(root, data, files, now, interval=interval, **options)
        report["planned_state_bytes"] = len(
            json.dumps(data, separators=(",", ":")).encode()
        )
        size = 0
    else:
        path = state_path(root, state)
        if action == "status":
            return status(path, now, interval)
        with locked(path):
            data = load(path)
            if action == "forget":
                removed = set(data["removed"])
                for name in files:
                    key = sources.fingerprint(str(Path(name)))
                    removed.add(key)
                    data["inputs"].pop(key, None)
                    data.get("skipped", {}).pop(key, None)
                    for parent, item in list(data["inputs"].items()):
                        if "comparison" in item and key in item["stamp"]:
                            del data["inputs"][parent]
                for series, plan in list(data.get("plans", {}).items()):
                    plan["paths"] = sorted(set(plan["paths"]) - removed)
                    if not plan["paths"]:
                        del data["plans"][series]
                data.update(
                    removed=sorted(removed),
                    pending=[],
                    token=None,
                    exceptions=[
                        e for e in data.get("exceptions", []) if e["key"] not in removed
                    ],
                    excluded=sorted(set(data.get("excluded", [])) - removed),
                )
                save(path, data)
                return {
                    "schema": OUTPUT,
                    "command": "forgotten",
                    "count": len(removed),
                    "authorized": False,
                }
            require(files or options.get("series"))
            now = time.time()
            before = data.copy()
            heartbeat = path.with_suffix(".heartbeat")
            pulse = load(heartbeat)
            pulse.update(started=now, trigger=trigger, interval=interval)
            # Separated from normalized evidence so idle cycles update only liveness.
            size = save(heartbeat, pulse)
            report = reconcile(root, data, files, now, interval=interval, **options)
            if report["changed"]:
                data["progress"] = time.time()
            if data != before:
                size += save(path, data)
            pulse["finished"] = time.time()
            size += save(heartbeat, pulse)
    report.update(
        trigger=trigger,
        run=sources.fingerprint([now, report["project"]]),
        next_due=pulse["finished"] + interval
        if action == "sync" and trigger != "manual"
        else None,
    )
    report["metrics"].update(
        written_bytes=size,
        elapsed_ms=round(1000 * (time.monotonic() - start), 3),
        cpu_ms=round(1000 * (time.process_time() - cpu), 3),
        peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    return report
