"""Only aggregate explicitly exported observations. Never send source events to the browser."""

import math

from .experience import sources


def _label(value):
    return value.strip()[:160] if isinstance(value, str) else ""


def _event(row):
    if row.get("estimated"):
        raise ValueError
    client = {"turn.completed": "codex", "result": "claude"}.get(row.get("type"))
    if client:
        key = row.get("turn_id" if client == "codex" else "session_id")
        incoming, outgoing = sources.usage_counts(row, client)
    else:
        key = row.get("id") or row.get("receipt") or row.get("request")
        incoming = sources.integer(row["input"])
        outgoing = sources.integer(row["output"])
    duration = row.get("duration_ms")
    if duration is None and type(row.get("seconds")) in (float, int):
        duration = row["seconds"] * 1000
        if not 0 <= duration < 2**63 or not math.isfinite(duration):
            raise ValueError
    elif duration is not None:
        duration = sources.integer(duration)
    if not isinstance(key, str) or not key.strip():
        raise ValueError
    return (client, key), (_label(row.get("agent")), _label(row.get("model")),
                                   incoming, outgoing, duration)


def summarize(path):
    report = {"groups": [], "skipped": 0, "partial": False}
    try:
        rows, report["partial"] = sources.parse(sources.read(path))
    except (OSError, ValueError, RecursionError):
        return {**report, "error": "Журнал недоступен или имеет неверный формат"}
    events = {}
    units = set()
    for row in rows:
        if row.get("type") and row["type"] not in ("turn.completed", "result"):
            continue
        if row.get("schema") == "experience/v1" and row.get("kind") != "call":
            continue
        try:
            key, event = _event(row)
            units.add(key[0])
            if key in events:
                if events[key] != event:
                    events[key] = None
                raise ValueError
            events[key] = event
        except (KeyError, TypeError, ValueError, OverflowError):
            report["skipped"] += 1
    if len(units) > 1:
        return {**report, "error": "Выберите один тип журнала, чтобы не учитывать вызовы повторно"}
    groups = {}
    for event in events.values():
        if event is None:
            report["skipped"] += 1
            continue
        agent, model, incoming, outgoing, duration = event
        group = groups.setdefault((agent, model), dict(agent=agent, model=model, count=0,
                                  input=0, output=0, duration_ms=0, timed=0))
        group["count"] += 1
        group["input"] += incoming
        group["output"] += outgoing
        if duration is not None:
            group["duration_ms"] += duration
            group["timed"] += 1
    report["duration_ms"] = round(sum(group["duration_ms"] for group in groups.values()))
    for group in groups.values():
        group["duration_ms"] = round(group["duration_ms"])
    report["groups"] = list(groups.values())
    return report
