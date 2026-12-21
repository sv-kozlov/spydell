"""Probe explicit exports, never discover personal session directories."""

import hashlib
import json
from pathlib import Path

from ..compat import SCHEMAS, stamp
from ..doctor import PACKAGE, package_info
from ..trace import _unique

MAX_BYTES = 16 * 1024 * 1024

# unit, producer, completeness evidence, limitations
FORMATS = {
    "ledger": ("call", "session_cost", "sent_ids", ["no_dispatch_manifest"]),
    "codex": ("turn", "turn.completed", "turn_id", ["not_call_level"]),
    "claude": ("session", "claude_export", "session_id", ["not_call_level"]),
    "report": (
        "check",
        "artifacts.report",
        "bound_query",
        ["scope_unknown", "run_unknown"],
    ),
    "compact": ("view", "artifacts.derive", "report", ["report_required"]),
    "observations": ("event", "experience/v1", "expected_ids", []),
    "sessions_archive": (
        "series",
        "compare_sessions",
        "plan+results",
        ["not_call_level"],
    ),
    "handoff_order": (
        "pair",
        "handoff",
        "order+case",
        ["order_only", "unknown_method"],
    ),
    "sessions_plan": ("pair", "compare_sessions", "plan", ["no_per_call_ledger"]),
    "sessions": (
        "trial",
        "compare_sessions",
        "plan+case+repeat+variant",
        ["needs_plan"],
    ),
    "cycles_plan": (
        "pair",
        "compare_cycles",
        "planned_pairs",
        ["no_per_call_ledger", "unknown_method"],
    ),
    "cycles_manifest": ("series", "compare_cycles", "plan", ["starts_not_plan"]),
    "cycle": ("trial", "compare_cycles", "profile+repeat+arm", ["needs_plan"]),
    "trials": ("trial", "experience-plan/v1", "plan_digest+pair+arm", ["needs_plan"]),
    "plan": ("pair", "experience-plan/v1", "plan_digest", []),
    "unknown": ("unknown", "unknown", None, ["unsupported"]),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    )


def reject(_):
    raise ValueError("invalid number")


def decode(raw):
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=reject)


def parse(data):
    try:
        obj = decode(data)
        rows = obj if isinstance(obj, list) else [obj]
        partial = False
    except (json.JSONDecodeError, UnicodeDecodeError):
        rows, partial = [], False
        for line in data.splitlines(keepends=True):
            if line.strip():
                try:
                    rows.append(decode(line))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    if line.endswith((b"\n", b"\r")):
                        raise
                    partial = True
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("invalid rows")
    return rows, partial


def archive_members(value):
    # Only paired-session sections are in scope. Other evidence, including
    # later runs embedded in the same file, must not be added to their costs.
    return {
        key: part
        for key, part in value.items()
        if isinstance(part, dict)
        and {"plan", "results"} <= part.keys()
        and isinstance(part["plan"], dict)
        and ("order" in part["plan"] or "skills" in part["plan"])
    }


def kind(rows):
    if not rows:
        return "unknown"
    first = rows[0]
    # A1 uses "schema" for the OpenSpec workflow, not an export version.
    if len(rows) == 1 and first.get("schema") in (*SCHEMAS, "spec-driven", None):
        if (
            first.get("operation") == "report"
            and {"results", "sources", "revision"} <= first.keys()
        ):
            return "report"
        if first.get("operation") in ("context", "handoff") and "change" in first:
            return "compact"
    if any("schema" in r for r in rows):
        if len(rows) == 1 and first.get("schema") == "experience-plan/v1":
            return "plan"
        if all(
            r.get("schema") == "experience/v1"
            and r.get("kind")
            in ("report", "dispatch", "call", "cohort", "step", "outcome", "run_link")
            for r in rows
        ):
            return "observations"
        return "unknown"
    if all(
        {"pair", "arm", "runs", "case", "repeat", "profile", "plan_digest"} <= r.keys()
        for r in rows
    ):
        return "trials"
    if len(rows) == 1:
        if archive_members(first):
            return "sessions_archive"
        if {
            "case",
            "order",
            "model",
            "candidate",
            "baseline",
        } <= first.keys() and first["case"] == "handoff":
            return "handoff_order"
        if {"plan", "policy", "skills"} <= first.keys():
            return "sessions_plan"
        if {"starts", "trees"} <= first.keys():
            return "cycles_plan" if "planned_pairs" in first else "cycles_manifest"
        if {"results", "sources", "revision"} <= first.keys():
            return "report"
        if {"profile", "arm", "repeat", "runs"} <= first.keys():
            return "cycle"
    if all({"case", "repeat", "variant", "turns"} <= r.keys() for r in rows):
        return "sessions"
    if all({"id", "agent"} <= r.keys() for r in rows):
        return "ledger"
    if all(r.get("type") == "result" for r in rows) and any(
        "session_id" in r or "usage" in r for r in rows
    ):
        return "claude"
    if any(r.get("type") == "turn.completed" for r in rows) and all(
        "type" in r for r in rows
    ):
        return "codex"
    return "unknown"


def source_path(root, name):
    rel = Path(name)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise ValueError("relative source required")
    current = root
    for part in rel.parts:
        current /= part
        if current.is_symlink():
            raise ValueError("links not supported")
    return current


def signature(path):
    value = stamp(path)
    if value is None:
        path.stat()  # Preserve the specific access error for the scheduler.
        raise OSError("file changed")
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("not a regular private input")
    return list(value)


def read(path, limit=MAX_BYTES):
    before = signature(path)
    with path.open("rb") as stream:
        data = stream.read(min(limit, MAX_BYTES) + 1)
    if signature(path) != before:
        raise OSError("file changed")
    if len(data) > min(limit, MAX_BYTES):
        raise ValueError("oversize")
    return data


def integer(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("invalid count")
    return value


def usage_counts(row, client="codex"):
    usage = row["usage"]
    incoming = integer(usage["input_tokens"])
    if client == "claude":
        incoming += sum(
            integer(usage.get(k, 0))
            for k in ("cache_creation_input_tokens", "cache_read_input_tokens")
        )
    return incoming, integer(usage["output_tokens"])


def describe(rows):
    label = kind(rows)
    unit, producer, key, gaps = FORMATS[label]
    gaps = list(gaps)
    if label == "report":
        report = rows[0]
        if not report.get("expected_build") or report.get("current") is not True:
            gaps.append("build_unconfirmed")
        if report.get("evidence_complete") is not True:
            gaps.append("incomplete_evidence")
    if label == "observations":
        for row in rows:
            if row["kind"] == "dispatch" and not isinstance(row.get("ids"), list):
                gaps.append("ids_missing")
    if label in ("codex", "claude", "ledger", "observations"):
        for row in rows:
            if label == "codex" and row.get("type") != "turn.completed":
                continue
            if label == "observations" and row["kind"] != "call":
                continue
            link = {"codex": "turn_id", "claude": "session_id"}.get(label, "id")
            if not isinstance(row.get(link), str) or not row[link].strip():
                gaps.append(link + "_missing")
            try:
                if label in ("codex", "claude"):
                    usage_counts(row, label)
                else:
                    integer(row["input"])
                    integer(row["output"])
                    if not row.get("agent"):
                        gaps.append("agent_missing")
            except (TypeError, KeyError, ValueError, AttributeError):
                gaps.append("usage_incomplete")
        gaps = list(dict.fromkeys(gaps))
    return {
        "format": label,
        "unit": unit,
        "producer": producer,
        "key": key,
        "gaps": gaps,
    }


def inspect(root, files):
    build = package_info(PACKAGE)
    result = []
    for name in files:
        binding = fingerprint(str(Path(name)))
        try:
            raw = read(source_path(root, name))
            rows, partial = parse(raw)
            item = describe(rows)
            if item["format"] == "sessions_archive":
                item["series_count"] = len(archive_members(rows[0]))
            if partial:
                item["gaps"].append("partial_tail")
            result.append(
                dict(item, source=binding, version=digest(raw), records=len(rows))
            )
        except (OSError, ValueError, RecursionError):
            result.append({"source": binding, "gaps": ["unreadable_or_invalid"]})
    return {
        "schema": "experience-inspect/v1",
        "version": build["version"],
        "build": build["build"],
        "sources": result,
        "authorized": False,
        "formats": {
            k: {"unit": v[0], "producer": v[1], "key": v[2], "gaps": v[3]}
            for k, v in FORMATS.items()
            if k != "unknown"
        },
    }
