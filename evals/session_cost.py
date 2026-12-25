"""Measure a complete request ledger separately from the leader's file size."""

import argparse
import json
from pathlib import Path


def summarize(rows, expected):
    missing, seen, by_agent = [], set(), {}
    cached_known = True
    for i, row in enumerate(rows, 1):
        key = row.get("id")
        actor = row.get("agent")
        if not key or key in seen or not actor:
            missing.append(f"Строка {i} без уникального вызова или исполнителя")
            continue
        seen.add(key)
        values = [row.get(k) for k in ("input", "output")]
        if not all(type(v) is int and v >= 0 for v in values):
            missing.append(f"{key} — неполный расход")
            continue
        entry = by_agent.setdefault(actor, {"calls": 0, "input": 0, "output": 0})
        entry["calls"] += 1
        entry["input"] += values[0]
        entry["output"] += values[1]
        cached = row.get("cached")
        if type(cached) is int and 0 <= cached <= values[0]:
            entry["cached"] = entry.get("cached", 0) + cached
        else:
            cached_known = False
        if row.get("estimated", False):
            missing.append(f"{key} — оценка по тексту")
    if not expected or len(seen) != expected:
        missing.append("Число вызовов не подтверждено")
    totals = {
        k: sum(v.get(k, 0) for v in by_agent.values())
        for k in ("input", "output", "cached")
    }
    if not cached_known or missing:
        totals["cached"] = None
    return {
        "by_agent": by_agent,
        "observed": totals,
        "issues": missing,
        "total": None if missing else totals["input"] + totals["output"],
    }


if __name__ == "__main__":
    import tiktoken

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument(
        "--expected", type=int, help="Number of calls logged across all participants"
    )
    parser.add_argument(
        "--skill",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "skills/spydell/SKILL.md",
    )
    args = parser.parse_args()
    rows = (
        json.loads(row) for row in args.ledger.read_text().splitlines() if row.strip()
    )
    result = summarize(rows, args.expected)
    result["skill_o200k_base"] = len(
        tiktoken.get_encoding("o200k_base").encode_ordinary(args.skill.read_text())
    )
    print(json.dumps(result, ensure_ascii=False))
