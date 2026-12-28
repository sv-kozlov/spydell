"""REQ9: explicit, local execution of approved standalone adapters."""

import json
import os
import selectors
import signal
import subprocess
import time
from contextlib import suppress
from uuid import uuid4

from ..formats import decode_json
from . import leases, permission
from .evidence import execution_parameters, summarize
from .history import STATES, save
from .schema import fields, require
from .selection import select
from .store import load


def _check(state, row):
    spec = state["plan"]["checks"][row["check_id"]]
    binding = state["catalog"]["bindings"][spec["binding"]]
    card = state["cards"].get(row["case"], {})
    return dict(
        {
            key: row[key]
            for key in (
                "check_id",
                "environment",
                "stage",
                "method",
                "case",
                "case_revision",
            )
        },
        adapter=binding["runner"],
        test=binding.get("test"),
        parameters=execution_parameters(spec),
        steps=[step["id"] for step in card.get("steps", [])],
    )


def _consume(proc, grant, observe):
    deadline = time.monotonic() + grant["timeout_seconds"]
    remaining = grant["output_bytes"]
    pending = bytearray()
    with selectors.DefaultSelector() as streams:
        for pipe in (proc.stdout, proc.stderr):
            streams.register(pipe, selectors.EVENT_READ)
        while streams.get_map():
            wait = deadline - time.monotonic()
            if wait <= 0:
                return "timeout"
            for key, _ in streams.select(wait):
                chunk = os.read(key.fd, min(65536, remaining + 1))
                if not chunk:
                    streams.unregister(key.fileobj)
                    continue
                if observe and key.fileobj is proc.stdout:
                    pending.extend(chunk[:remaining])
                    while b"\n" in pending:
                        if time.monotonic() >= deadline:
                            return "timeout"
                        line, _, pending = pending.partition(b"\n")
                        observe(line)
                remaining -= len(chunk)
                if remaining < 0:
                    return "output_limit"
        if pending:
            observe(pending)
        try:
            proc.wait(timeout=deadline - time.monotonic())
        except subprocess.TimeoutExpired:
            return "timeout"
    return "completed" if proc.returncode == 0 else "tool_error"


def _start(grant, assignment, phase):
    actions = grant["runners" if phase == "run" else phase]
    job = dict(assignment, phase=phase, actions=actions)
    path = grant["cwd"] / "assignment.json"
    path.unlink(missing_ok=True)
    with path.open("x") as stream:
        json.dump(job, stream)
    path.chmod(0o400)
    permission.check_snapshot(grant)
    return subprocess.Popen(
        grant["argv"],
        cwd=grant["cwd"],
        env=grant["env"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )


def _phase(grant, assignment, phase, observe=None):
    try:
        proc = _start(grant, assignment, phase)
    except ValueError as exc:
        reason = str(exc).split(":")[0]
        if reason not in (
            "snapshot_unavailable",
            "profile_changed",
            "version_mismatch",
        ):
            reason = "permission_denied"
        return {"status": reason, "exit": None, "phase": phase}
    except OSError:
        return {"status": "runner_unavailable", "exit": None, "phase": phase}
    with proc:
        try:
            status = _consume(proc, grant, observe)
        except OSError:
            status = "tool_error"
        except KeyboardInterrupt:
            status = "cancelled"
        except (ValueError, RecursionError):
            status = "invalid_output"
        finally:
            # Descendants may keep working after the adapter exits or closes its pipes.
            with suppress(ProcessLookupError):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except PermissionError:
                    # Darwin may report EPERM while the dead leader awaits collection.
                    proc.wait(timeout=0.1)
                    os.killpg(proc.pid, signal.SIGKILL)
    if proc.returncode in (-signal.SIGINT, -signal.SIGTERM, 130):
        status = "cancelled"
    return {"status": status, "exit": proc.returncode, "phase": phase}


def _strings(value):
    if isinstance(value, dict):
        yield from value
        value = list(value.values())
    if isinstance(value, list):
        for part in value:
            yield from _strings(part)
    elif isinstance(value, str):
        yield value


def _record(attempts, finished, checks, line, run_id, secrets):
    fact = decode_json(line.decode("utf-8"))
    safe = json.dumps(fact, ensure_ascii=False, allow_nan=False)
    safe.encode("utf-8")
    require(
        not any(
            secret and secret in text for text in _strings(fact) for secret in secrets
        ),
        "private_output",
    )
    step = isinstance(fact, dict) and "step_id" in fact
    extra = (
        "step_id"
        if step
        else (
            "execution_id effect contract participants substitutes provider_state real metrics actual"
        )
    )
    fields(
        fact,
        "event",
        "check_id status",
        "observed proof reason channel defect " + extra,
        texts="check_id status step_id execution_id channel",
    )
    key = fact.pop("check_id")
    require(key in checks and fact["status"] in STATES, "event")
    check = checks[key]
    expected = {"direct_ui": "browser", "direct_cli": "cli"}.get(check["method"])
    require(not expected or fact.get("channel") == expected, "channel")
    attempt = attempts.get(key)
    require(key not in finished, "duplicate")
    if not attempt:
        attempt = dict(
            {k: v for k, v in check.items() if k not in ("case", "steps")},
            attempt_id=uuid4().hex,
            execution_id=run_id,
            executor="runner",
            steps=[],
            status="interrupted",
        )
    if step:
        index = len(attempt["steps"])
        require(
            index < len(check["steps"]) and check["steps"][index] == fact["step_id"],
            "step",
        )
        if "channel" in fact:
            attempt["channel"] = fact["channel"]
        fact["id"] = fact.pop("step_id")
        attempt["steps"].append(fact)
    else:
        attempt.update(fact)
        finished.add(key)
    attempts[key] = attempt


def _status(item, replayed):
    return dict(
        {k: v for k, v in item.items() if k not in ("owner", "pid", "intent")},
        replayed=replayed,
    )


def run(project, args, channel):
    """Run one approved request, returning its durable status."""
    previous = leases.previous(project, args)
    if previous:
        channels = permission._approved(project)["channels"]
        require(
            isinstance(channels, list)
            and channel in ("cli", "mcp")
            and channel in channels,
            "channel_denied",
        )
        return _status(previous, True)
    state = load(project, args["change"])
    with permission.authorize(project, state, args, channel) as grant:
        require(not select(project, state, args)["gaps"], "selection_not_ready")
        checks = {row["check_id"]: _check(state, row) for row in grant["rows"]}
        item = leases.reserve(project, args, [grant["resource"]])
        if item.get("replayed"):
            return _status(item, True)
        assignment = {
            "schema": "spydell.assignment/v1",
            "run_id": item["run_id"],
            "checks": list(checks.values()),
        }
        started = time.time()
        item = leases.transition(project, item, "starting", "pending")
        attempts = {}
        finished = set()

        def observe(line):
            nonlocal item
            _record(
                attempts, finished, checks, line, item["run_id"], grant["env"].values()
            )
            item = leases.transition(
                project,
                item,
                "running",
                "pending",
                observations=list(attempts.values()),
            )

        command = _phase(grant, assignment, "setup")
        if command["exit"] is None:
            item = leases.transition(
                project, item, "failed", "passed", command=command, attempts=0
            )
            return _status(item, False)
        try:
            if command["status"] == "tool_error":
                command["status"] = "setup_failed"
            elif command["status"] == "completed":
                item = leases.transition(project, item, "running", "pending")
                command = _phase(grant, assignment, "run", observe)

        finally:
            finish = _phase(grant, assignment, "cleanup")
            cleanup = "passed" if finish["status"] == "completed" else "failed"
        status = command["status"]
        doc = {
            "schema": "spydell.run/v1",
            "project": state["project"],
            "change": args["change"],
            "run_id": item["run_id"],
            "request_id": args["request_id"],
            "revision": args["revision"],
            "build": args["build"],
            "versions": grant["versions"],
            "actor": grant["actor"],
            "started": started,
            "finished": time.time(),
            "command": command,
            "cleanup": cleanup,
            "attempts": list(attempts.values()),
        }
        source = "runner:" + grant["actor"]
        if command["phase"] == "run" and status in ("completed", "tool_error"):
            delivery = {
                "doc": doc,
                "digest": grant["digest"],
                "trusted": True,
                "sources": [source],
            }
            summary = summarize(state, [delivery], args["build"])
            statuses = {
                row["status"]
                for row in summary["obligations"]
                if row["check_id"] in checks
                and row["environment"] == args["environment"]
            }
            if "failed" in statuses:
                status = "test_failed"
            elif status == "completed" and "missing" in statuses:
                status = "missing_results"
            command["status"] = status
        save(project, state, doc, source, trusted=True)
        outcome = "completed" if status == "completed" else "failed"
        if status == "cancelled":
            outcome = "cancelled"
        if cleanup == "failed":
            outcome = "cleanup_failed"
        item = leases.transition(
            project,
            item,
            outcome,
            cleanup,
            command=command,
            observations=[],
            attempts=len(attempts),
        )
        return _status(item, False)
