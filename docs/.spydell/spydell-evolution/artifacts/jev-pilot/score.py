"""Recompute paired end-to-end results without network or executing generated code."""

import csv
import json
import math
import statistics
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "context-selection"))
from rank import bm25, order, requests, sha


def check_source(t):
    assert (
        subprocess.check_output(["git", "rev-parse", t["fix"] + "^"], text=True).strip()
        == t["parent"]
    )
    text = ""
    for name, ranges in t["files"].items():
        code = subprocess.check_output(
            ["git", "show", t["parent"] + ":spydell/" + name + ".py"], text=True
        ).splitlines()
        text += "\n" + name + ".py\n"
        for a, b in ranges:
            text += (
                "\n".join(
                    str(i) + "|" + code[i - 1] for i in range(a, min(b, len(code)) + 1)
                )
                + "\n...\n"
            )
    assert sha(text) == t["source_hash"]
    return text


def verify(plan, rows):
    assert (
        sha(plan) == "5f019e2d52291df2a227b0e5d448d3b1af125990559df7159ac3dc6b2fee11ad"
    )
    tasks = {t["id"]: t for t in plan["tasks"]}
    controls = json.loads((HERE / "controls.json").read_text())
    for name, t in tasks.items():
        check = controls[name]
        assert check["before"]["failed"] == t["red"] and t["red"]
        assert check["after"]["failed"] == [] and check["reference_probe"]
        assert check["before"]["tests"] == check["after"]["tests"] == t["n"]
    snippets = {k: check_source(t) for k, t in tasks.items()}
    assert len(rows) == 64 and {(r["arm"], r["task"], r["repeat"]) for r in rows} == {
        (a, k, n) for a in plan["arms"] for k in tasks for n in range(2)
    }
    assert len({r["calls"]["jev"]["receipt"] for r in rows if r["arm"] == "jev"}) == 16
    green = json.loads((HERE / "green.json").read_text())
    assert len(green) == sum(r["passed"] for r in rows)
    for r in rows:
        arm = r["arm"]
        if r["passed"]:
            name = f"{r['repeat']}-{r['task']}-{arm}"
            assert (
                sha(green[name])
                == r["calls"][f"try{len(r['checks']) - 1}"]["answer_hash"]
            )
        t = tasks[r["task"]]
        c = t["cards"][::-1] if r["repeat"] else t["cards"]
        p, q = requests(dict(t, cards=c, track="experience"))
        calls = r["calls"]
        if arm == "jev":
            v = calls[arm]
            assert v["request"] == sha(p) and v["model"].startswith(plan["selector"])
            assert Decimal(v["paid"]) == Decimal("0.000000021") * v["input"]
            idx = order(v["scores"])[:6]
        elif arm == "lead":
            q[0]["content"] = (
                q[0]["content"]
                .replace("три наиболее", "шесть наиболее")
                .replace("трёх разных", "шести разных")
            )
            assert calls[arm]["request"] == sha(
                {
                    "model": plan["model"],
                    "store": False,
                    "stream": False,
                    "reasoning": {"effort": "low"},
                    "max_output_tokens": 1400,
                    "input": q,
                }
            )
            idx = [j - 1 for j in json.loads(calls[arm]["answer"])]
            assert len(set(idx)) == len(idx) == 6 and min(idx) >= 0 and max(idx) < 12
        elif arm == "auto":
            idx = order(bm25(t["query"], [a["text"] for a in c]))[:6]
        else:
            idx = list(range(12))
        assert [c[i]["ref"] for i in idx] == r["refs"]
        msg = [
            {"role": "system", "content": plan["system"]},
            {
                "role": "user",
                "content": "Задача: "
                + t["query"]
                + "\nПрежние наблюдения:\n"
                + "\n".join(c[i]["text"] for i in idx)
                + "\nИсходники:"
                + snippets[t["id"]],
            },
        ]
        assert calls["try0"]["request"] == sha(
            {
                "model": plan["model"],
                "stream": False,
                "store": False,
                "reasoning": {"effort": "low"},
                "max_output_tokens": 4200,
                "input": msg,
            }
        )
        assert len(r["checks"]) == 1 + int(not r["checks"][0]["passed"])
        assert set(calls) == (
            {"try0"}
            | ({"try1"} if len(r["checks"]) == 2 else set())
            | ({arm} if arm in ("jev", "lead") else set())
        )
        assert r["passed"] == r["checks"][-1]["passed"] == ("extra" in r)
        assert all(not z["passed"] or z["count"] == t["n"] for z in r["checks"])
        for stage, v in calls.items():
            if stage != "jev":
                assert v["model"] == plan["model"] and v["paid"] == 0
                assert (
                    0
                    < Decimal(v["allowance"])
                    <= 4 * Decimal(v["tariff"]) + Decimal("0.0000001")
                )
        assert (
            sum(v["seconds"] for v in calls.values())
            + sum(z["seconds"] for z in r["checks"])
            <= r["seconds"]
        )


def flatten(r):
    calls = r["calls"]

    def total(name):
        return float(sum(Decimal(v[name]) for v in calls.values()))

    check = r["checks"][-1]
    return {
        "task": r["task"],
        "arm": r["arm"],
        "repeat": r["repeat"],
        "first": r["checks"][0]["passed"],
        "passed": r["passed"],
        "audited": r.get("extra", {}).get("ok", False),
        "attempts": len(r["checks"]),
        "final": check["kind"],
        "elapsed_s": r["seconds"],
        "selection_s": r["selection"],
        "preparation_s": r["prep"],
        "execution_s": sum(
            v["seconds"] for k, v in calls.items() if k.startswith("try")
        ),
        "tests_s": sum(v["seconds"] for v in r["checks"]),
        "tariff": total("tariff"),
        "paid": total("paid"),
        "allowance": total("allowance"),
        "input": int(total("input")),
        "output": int(total("output")),
        "cached": int(total("cache")),
        "initial_input": calls["try0"]["input"],
        "failed_tests": " ".join(check.get("failed", [])),
        "selected": " ".join(r["refs"]),
    }


def stats(group):
    def total(k):
        return round(sum(r[k] for r in group), 10)

    def avg(k):
        return round(statistics.mean(r[k] for r in group), 5)

    def per(k):
        return round(total(k) / total("audited"), 8) if total("audited") else None

    return {
        "n": len(group),
        "first": total("first"),
        "passed": total("passed"),
        "audited": total("audited"),
        "attempts": total("attempts"),
        "seconds": total("elapsed_s"),
        "mean": avg("elapsed_s"),
        "median": round(statistics.median(r["elapsed_s"] for r in group), 3),
        "p95": sorted(r["elapsed_s"] for r in group)[math.ceil(0.95 * len(group)) - 1],
        "select": avg("selection_s"),
        "prepare": avg("preparation_s"),
        "execute": avg("execution_s"),
        "tests": avg("tests_s"),
        "tariff": total("tariff"),
        "paid": total("paid"),
        "allowance": total("allowance"),
        "tariff_per_pass": per("tariff"),
        "seconds_per_pass": per("elapsed_s"),
        "input": total("input"),
        "cached": total("cached"),
        "output": total("output"),
        "initial_input": avg("initial_input"),
        "outcomes": dict(Counter(r["final"] for r in group)),
        "by_task": {
            k: sum(r["audited"] for r in group if r["task"] == k)
            for k in sorted({r["task"] for r in group})
        },
    }


def main():
    plan = json.loads((HERE / "protocol.json").read_text())
    rows = [
        json.loads(line) for line in (HERE / "cycles.jsonl").read_text().splitlines()
    ]
    verify(plan, rows)
    flat = [flatten(r) for r in rows]
    with (HERE / "comparison.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=flat[0], lineterminator="\n")
        w.writeheader()
        w.writerows(flat)
    out = {}
    for a in plan["arms"]:
        group = sorted(
            [r for r in flat if r["arm"] == a], key=lambda r: (r["repeat"], r["task"])
        )
        out[a] = stats(group)
        out[a]["by_order"] = [stats(group[i : i + 8]) for i in (0, 8)]
        print(a, {k: v for k, v in out[a].items() if k != "by_order"})
    (HERE / "metrics.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main()
