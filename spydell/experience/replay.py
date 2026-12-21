"""Offline replay of saved trials. Never import or execute a trial runner."""

import re
from collections import defaultdict
from fractions import Fraction
from statistics import median

from . import sources
from .observations import ident, normalize, require, summary
from .sources import fingerprint, integer, usage_counts

ARMS = ("base", "candidate")
SESSION_POLICY = "f0bf38d97e8c39d2034b419cae4286fe78f46dd7f97e867cb050cdb60cb5569f"
METHODS = {
    "sessions-A": {
        "version": 1,
        "scope": "sessions-A",
        "pairs": 3,
        "rule": "max(candidate)<min(base)",
    },
    "A1-V12/V13": {
        "version": 1,
        "scope": "A1-V12/V13",
        "pairs": 3,
        "rule": "each lower and median reduction >= 5%",
    },
}
INVALID = (
    OSError,
    ValueError,
    KeyError,
    TypeError,
    IndexError,
    AttributeError,
    RecursionError,
    OverflowError,
)


def series_paths(folder):
    folder.stat()
    require(folder.is_dir())
    return sorted(
        path
        for path in folder.iterdir()
        if path.name in ("plan.json", "results.jsonl", "manifest.json")
        or re.fullmatch(r"[^.]+-\d+-(base|candidate)\.json", path.name)
    )


def load_series(paths, *, retry_io):
    files, rows, errors = {}, [], set()
    plan = None
    size = 0
    for path in paths:
        try:
            require(
                not path.is_symlink()
                and path.stat().st_size <= sources.MAX_BYTES - size
            )
            raw = sources.read(path, sources.MAX_BYTES - size)
            size += len(raw)
            files[fingerprint(path.name)] = sources.digest(raw)
            items, tail = sources.parse(raw)
            if tail:
                errors.add("partial_tail")
            if path.name == "plan.json":
                require(not tail and len(items) == 1)
                plan = items[0]
            elif path.name == "manifest.json":
                require(sources.kind(items) == "cycles_manifest")
            else:
                rows.extend(items)
        except OSError:
            # Scheduled reads must not turn a transient error into a cached observation.
            if retry_io:
                raise
            errors.add("unavailable")
        except INVALID:
            errors.add("invalid_file")
    return plan, rows, files, errors


def plan_index(plan):
    """Expand only an explicit plan. Never infer expected operations from results."""
    expected = {}
    token = fingerprint(plan)
    if sources.kind([plan]) == "sessions_plan":
        method = (
            "sessions-A"
            if sources.digest(plan["policy"].encode()) == SESSION_POLICY
            else None
        )
        groups = defaultdict(list)
        require(
            all(
                plan.get(k)
                for k in ("model", "timeout", "skills", "code", "cases", "launcher")
            )
        )
        require(all(plan["skills"].get(k) for k in ("baseline", "candidate")))
        for case, n, variant in plan["plan"]:
            ident(case)
            require(integer(n) > 0)
            groups[case, n].append(variant)
        for (case, n), variants in groups.items():
            roles = ("cli", "mcp") if case == "transport" else ("baseline", "candidate")
            require(sorted(variants) == sorted(roles))
            require(case == "transport" or case in plan["cases"])
            for arm, role in zip(ARMS, roles):
                expected[case, n, role] = {
                    "pair": fingerprint([token, case, n, roles]),
                    "arm": arm,
                    "case": case,
                    "profile": case,
                    "model": plan["model"],
                    "build": plan["skills"].get(role, plan["skills"]["candidate"]),
                    "repeat": n,
                    "position": variants.index(role) + 1,
                    "continuation": "always" if case == "handoff" else "never",
                }
    else:
        require(plan["schema"] == "experience-plan/v1")
        for field in ("series", "model", "environment"):
            ident(plan[field])
        for arm in ARMS:
            ident(plan["builds"][arm])
        method = plan.get("scope")
        if (
            method not in METHODS
            or fingerprint(plan.get("method")) != fingerprint(METHODS[method])
            or plan.get("method_digest") != fingerprint(METHODS[method])
        ):
            method = None
        unique = set()
        conditions = {}
        for pair in plan["plan"]:
            for name in ("id", "case", "profile", "inputs", "selection"):
                ident(pair[name])
            require(integer(pair["repeat"]) > 0)
            key = pair["case"], pair["profile"], pair["repeat"]
            require(key not in unique and pair["first"] in ARMS)
            unique.add(key)
            context = pair["inputs"], pair["selection"], pair["continuation"]
            require(conditions.setdefault(key[:2], context) == context)
            require(pair["continuation"] in ("always", "never", "if_scope"))
            for arm in ARMS:
                require((pair["id"], arm) not in expected)
                expected[pair["id"], arm] = {
                    "series": plan["series"],
                    "method_digest": plan.get("method_digest"),
                    "pair": pair["id"],
                    "arm": arm,
                    "case": pair["case"],
                    "profile": pair["profile"],
                    "repeat": pair["repeat"],
                    "inputs": pair["inputs"],
                    "selection": pair["selection"],
                    "build": plan["builds"][arm],
                    "model": plan["model"],
                    "environment": plan["environment"],
                    "plan_digest": token,
                    "position": 1 if arm == pair["first"] else 2,
                    "continuation": pair["continuation"],
                }
    require(expected)
    return expected, method


def usage(row):
    """Return observed tokens even for interrupted attempts, separately from completeness."""
    runs = row.get("turns", row.get("runs", []))
    require(isinstance(runs, list))
    values = []
    for run in runs:
        try:
            values.append(usage_counts(run))
        except (KeyError, ValueError, TypeError):
            continue
    observed = tuple(map(sum, zip(*values))) if values else None
    return observed, bool(runs) and len(values) == len(runs)


def trial(root, row, op):
    issues = []
    checks = row.get("checks", {})
    require(isinstance(checks, dict))
    runs = row.get("turns", row.get("runs", []))
    counters, accounted = usage(row)
    tokens = sum(counters) if counters else None
    for field in op:
        if field in row and (
            type(row[field]) is not type(op[field]) or row[field] != op[field]
        ):
            issues.append(field + "_mismatch")
    for run in runs:
        for field in op:
            if field in run and (
                type(run[field]) is not type(op[field]) or run[field] != op[field]
            ):
                issues.append("run_" + field + "_mismatch")
    requirement = op["continuation"]
    if requirement == "if_scope":
        if type(checks.get("scope")) is not bool:
            issues.append("condition_unknown")
        requirement = "always" if checks.get("scope") is True else "never"
    if len(runs) != (2 if requirement == "always" else 1):
        issues.append("continuation_mismatch")
    if any(type(r.get("exit")) is not int or r["exit"] != 0 for r in runs):
        issues.append("interrupted")
    quality = None
    ledger = None
    if "plan_digest" in op:
        require(sources.kind([row]) == "trials" and "turns" not in row)
        for field in (
            "case",
            "profile",
            "repeat",
            "inputs",
            "selection",
            "build",
            "position",
            "plan_digest",
        ):
            if field not in row:
                issues.append(field + "_mismatch")
        if (
            checks
            and all(type(v) is bool for v in checks.values())
            and isinstance(row.get("proof"), str)
            and row["proof"].strip()
        ):
            quality = all(checks.values()) if "required" in checks else None
        if row.get("ledger"):
            events = normalize(row["ledger"], root)
            require(all(e["kind"] in ("dispatch", "call") for e in events))
            data = summary(events)
            require(len(data["jobs"]) == 1)
            ledger = next(iter(data["jobs"].values()))
            actual = ledger["observed"]
            for values in ledger["provenance"].values():
                for field in values.keys() & op.keys():
                    if values[field] and values[field] != fingerprint(op[field]):
                        issues.append("call_" + field + "_mismatch")
            if (
                data["gaps"]
                or ledger["total"] != tokens
                or (actual["input"], actual["output"]) != counters
            ):
                issues.append("ledger_mismatch")
        else:
            issues.append("missing_ledger")
    else:
        require(sources.kind([row]) == "sessions" and "runs" not in row)
    if not accounted:
        issues.append("usage_unknown")
    timing = row.get("timing")
    elapsed = None
    if isinstance(timing, dict) and type(timing.get("included")) is bool:
        total = integer(timing["elapsed_ms"])
        overhead = integer(timing["observer_ms"])
        elapsed = {
            "elapsed_ms": total,
            "observer_ms": overhead,
            "included": timing["included"],
            "combined_ms": total if timing["included"] else total + overhead,
        }
    return {
        "observed": tokens,
        "quality": quality,
        "issues": sorted(set(issues)),
        "turns": len(runs),
        "timing": elapsed,
        "calls": ledger["matched"] if ledger else [],
        "complete": not issues,
    }


def valid_repeats(pairs, method):
    count = METHODS[method]["pairs"]
    return len(pairs) == count and {p["repeat"] for p in pairs} == set(
        range(1, count + 1)
    )


def decision(pairs, method):
    if (
        not method
        or not all(p["complete"] for p in pairs)
        or not valid_repeats(pairs, method)
    ):
        return None
    if not all(p[arm]["quality"] is True for arm in ARMS for p in pairs):
        return None
    base, candidate = ([p[arm]["observed"] for p in pairs] for arm in ARMS)
    if not min(base):
        return None
    reduction = median(Fraction(a - b, a) for a, b in zip(base, candidate))
    passed = (
        max(candidate) < min(base)
        if method == "sessions-A"
        else all(a > b for a, b in zip(base, candidate))
        and reduction >= Fraction(1, 20)
    )
    return {
        "saving_condition": passed,
        "median_reduction_pct": float(100 * reduction),
        "base": sum(base),
        "candidate": sum(candidate),
    }


def compare(root, name):
    return compare_files(root, series_paths(sources.source_path(root, name)))


def compare_files(root, paths, *, retry_io=False):
    plan, rows, files, errors = load_series(paths, retry_io=retry_io)
    result = {
        "schema": "experience-comparison/v1",
        "files": files,
        "plan_digest": fingerprint(plan) if plan else None,
        "expected": None,
        "completed": None,
        "missing": None,
        "complete_pairs": None,
        "pairs": [],
        "groups": [],
        "authorized": False,
        "recommendation": None,
        "method": None,
        "mode": "descriptive",
        "command": "ok",
        "assessment": "partial",
    }
    rows = {fingerprint(r): r for r in rows}
    observed = []
    observed_by_operation = {}
    seen_operations = set()
    overlap = False
    incomplete = 0
    for row in rows.values():
        try:
            operation = fingerprint(
                [
                    row.get(k)
                    for k in ("case", "profile", "repeat", "variant", "arm", "pair")
                ]
            )
            if operation in seen_operations:
                overlap = True
            seen_operations.add(operation)
            value, complete = usage(row)
            role = row.get("arm", row.get("variant"))
            observed_by_operation[fingerprint(row)] = {
                "operation": operation,
                "role": role if role in (*ARMS, "baseline", "cli", "mcp") else None,
                "profile": fingerprint(row.get("profile", row.get("case"))),
                "tokens": sum(value) if value else None,
                "usage_complete": complete,
            }
            incomplete += not complete
            if value is not None:
                observed.append(sum(value))
        except INVALID:
            incomplete += 1
            errors.add("invalid_usage")
    result.update(
        records=len(rows),
        observed_tokens=sum(observed) if observed and not overlap else None,
        observed_attempts=sorted(observed),
        observations=dict(sorted(observed_by_operation.items())),
        unknown_usage=incomplete,
    )
    if incomplete:
        errors.add("usage_unknown")
    try:
        index, method = plan_index(plan) if plan else ({}, None)
        require(index)
    except INVALID:
        errors.add("invalid_plan" if plan else "no_plan")
        return dict(result, issues=sorted(errors))
    if not method:
        errors.add("unknown_method")
    native = sources.kind([plan]) == "sessions_plan"
    if not native:
        result["series"] = ident(plan["series"])
    by_key = defaultdict(list)
    for row in rows.values():
        try:
            key = (
                (row["case"], integer(row["repeat"]), row["variant"])
                if native
                else (row["pair"], row["arm"])
            )
            require(key in index)
            by_key[key].append(row)
        except INVALID:
            errors.add("unexpected_operation")
    pairs, calls = {}, defaultdict(list)
    for key, op in index.items():
        pid = fingerprint(op["pair"])
        pair = pairs.setdefault(
            pid,
            {
                "id": pid,
                "case": ident(op["case"]),
                "profile": ident(op["profile"]),
                "repeat": op["repeat"],
            },
        )
        entries = by_key[key]
        if len(entries) != 1:
            side = {
                "complete": False,
                "issues": ["conflict" if entries else "missing"],
                "attempts": sorted(fingerprint(e) for e in entries),
            }
        else:
            try:
                side = trial(root, entries[0], op)
            except INVALID:
                side = {"complete": False, "issues": ["invalid_trial"]}
        for call in side.get("calls", []):
            calls[call].append(side)
        pair[op["arm"]] = side
    for owners in calls.values():
        if len(owners) > 1:
            result["observed_tokens"] = None
            for side in owners:
                side["complete"] = False
                if "duplicate_call" not in side["issues"]:
                    side["issues"].append("duplicate_call")
    groups = defaultdict(list)
    completed = missing = 0
    for p in pairs.values():
        p["complete"] = all(p[a]["complete"] for a in ARMS)
        for arm in ARMS:
            completed += p[arm]["complete"]
            missing += "missing" in p[arm]["issues"]
        if p["complete"]:
            p["delta_tokens"] = p["candidate"]["observed"] - p["base"]["observed"]
            if all(p[arm]["timing"] for arm in ARMS):
                p["delta_ms"] = (
                    p["candidate"]["timing"]["combined_ms"]
                    - p["base"]["timing"]["combined_ms"]
                )
        groups[p["case"], p["profile"]].append(p)
    if completed != len(index):
        errors.add("incomplete_plan")
    quality = {p[a].get("quality") for p in pairs.values() for a in ARMS}
    if False in quality:
        errors.add("quality_failed")
    if None in quality:
        errors.add("quality_unconfirmed")
    if method and not all(valid_repeats(group, method) for group in groups.values()):
        errors.add("insufficient_repeats")
    if any(p["base"].get("observed") == 0 for p in pairs.values()):
        errors.add("zero_baseline")
    for (case, profile), subset in groups.items():
        verdict = decision(subset, method) if not errors else None
        result["groups"].append(
            {
                "case": case,
                "profile": profile,
                "expected": len(subset),
                "complete": sum(p["complete"] for p in subset),
                "decision": verdict,
                "rejected": sum(p["candidate"].get("quality") is False for p in subset),
                "quality_unknown": sum(
                    p["candidate"].get("quality") is None for p in subset
                ),
                "accepted": sum(
                    p["candidate"].get("quality") is True and p["candidate"]["complete"]
                    for p in subset
                ),
            }
        )
    result["assessment"] = (
        "rejected"
        if errors == {"quality_failed"}
        else "partial"
        if errors
        else "observed"
    )
    return dict(
        result,
        mode="planned",
        method=method,
        expected=len(index),
        completed=completed,
        missing=missing,
        complete_pairs=sum(p["complete"] for p in pairs.values()),
        pairs=list(pairs.values()),
        issues=sorted(errors),
    )
