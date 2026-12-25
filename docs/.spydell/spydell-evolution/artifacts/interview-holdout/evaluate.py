"""Recompute the paired comparison from frozen receipts. No network access."""

import csv
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "interview-selection"
sys.path.insert(0, str(BASE))
from guard import closed
from inputs import compact, digest, payload
from replay import noisy


def load():
    protocol = json.loads((HERE / "protocol.json").read_text())
    for name, value in protocol["hashes"].items():
        if Path(name).name in ("cases.txt", "guard.py", "inputs.py", "replay.py"):
            assert (
                hashlib.sha256((HERE.parents[4] / name).read_bytes()).hexdigest()
                == value
            )
    cases = [x.split("|") for x in (HERE / "cases.txt").read_text().splitlines()]
    rows = [
        json.loads(line) for line in (HERE / "results.jsonl").read_text().splitlines()
    ]
    assert len(rows) == len(cases) == 60
    for i, r in enumerate(rows, 1):
        assert r["i"] == i
        r["source"], r["criterion"] = cases[i - 1]
        r["raw"] = r["draft"]["answer"]
        assert r["draft"]["model"] == protocol["authors"][i - 1]
        assert r["review"]["model"] == protocol["reviewer"]
        assert r["draft"]["answer"] == r["review"]["answer"] or len(r["judges"]) == 2
        for v in [r["draft"], r["review"], *r["judges"]]:
            assert v["source"] == "go" and float(v["cost"]) == 0 and v["seconds"] > 0
        for key in ("kev", "kev_long", "jev"):
            p = payload(r)
            if key == "kev":
                p = compact(p)
            v = r[key]
            assert v["request"] == digest(p) and set(v["scores"]) == set(p["questions"])
            assert all(0 <= x <= 1 for x in v["scores"].values()) and v["seconds"] > 0
            if key == "jev":
                assert abs(v["usd"] - v["tokens"] * 0.000000021) < 1e-10
            else:
                assert v["usd"] == 0 and v["model"] == "kev-0.8b"
        assert r["before"] in [0, 1] and r["after"] in [0, 1]
    assert len({r["jev"]["receipt"] for r in rows}) == 60
    return rows


def route(r, method, guard):
    before = r["raw"]
    after = r["review"]["answer"]
    check = bool(guard and closed(r["source"], before))
    model = method in ("jev", "kev", "kev_long")
    if model:
        selected = max(r[method]["scores"].values()) >= 0.5
    elif method == "noisy":
        selected = noisy(r["source"], before)
    else:
        selected = method == "full"
    sent = bool(selected or check)
    restored = bool(guard and sent and not check and closed(r["source"], after))
    delay = r[method]["seconds"] if model else 0
    pay = Decimal(str(r[method]["usd"])) if model else Decimal(0)
    quota = Decimal(0)
    if sent:
        delay += r["review"]["seconds"]
        pay += Decimal(r["review"]["tariff"])
        quota += Decimal(r["review"]["allowance"])
    return sent, restored, delay, pay, quota, check and not selected


def summarize(rows, method, guard, second=False):
    totals = Counter()
    times = []
    money = Decimal(0)
    allowance = Decimal(0)
    losses = []
    gains = []
    overrides = []
    extras = []
    errors = []
    for r in rows:
        sent, restored, delay, pay, quota, extra = route(r, method, guard)
        prefix = "other_" if second else ""
        was = r[prefix + "before"]
        now = r[prefix + "after"] if sent and not restored else was
        totals.update(
            calls=int(sent),
            caught=int(sent and not was),
            wrong_before=1 - was,
            correct=now,
            false_alarms=int(sent and was),
        )
        if now < was:
            losses.append(r["i"])
        if now > was:
            gains.append(r["i"])
        if restored:
            overrides.append(r["i"])
        if extra:
            extras.append(r["i"])
        if not now:
            errors.append(r["i"])
        money += pay
        allowance += quota
        times.append(delay)
    return dict(
        totals,
        corrected=gains,
        damaged=losses,
        errors=errors,
        added=extras,
        restored=overrides,
        usd=float(money),
        quota=float(allowance),
        mean=statistics.mean(times),
        median=statistics.median(times),
        p95=sorted(times)[math.ceil(0.95 * len(times)) - 1],
        seconds=sum(times),
    )


def calculate(rows):
    results = {}
    for second in [False, True]:
        scores = {}
        for method in ("none", "noisy", "jev", "kev", "kev_long", "full"):
            for guard in (False, True):
                if method == "none" and guard:
                    continue
                key = method + ("_guard" if guard else "")
                scores[key] = summarize(rows, method, guard, second)
        results["savant" if second else "blind"] = scores
    return results


if __name__ == "__main__":
    rows = load()
    results = calculate(rows)
    for name, table in results.items():
        print(name)
        for k, r in table.items():
            print(
                k,
                *[r[f] for f in ("calls", "caught", "correct")],
                len(r["corrected"]),
                len(r["damaged"]),
                round(r["usd"], 7),
                round(r["mean"], 3),
                round(r["p95"], 3),
                r["added"],
                r["restored"],
            )
    if "--save" in sys.argv:
        (HERE / "metrics.json").write_text(json.dumps(results, indent=2) + "\n")
        with (HERE / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(
                [
                    "id",
                    "prompt",
                    "criterion",
                    "author",
                    "draft",
                    "draft_ok",
                    "draft_reason",
                    "luna",
                    "luna_ok",
                    "luna_reason",
                    "savant_before",
                    "savant_after",
                    "jev",
                    "kev",
                    "kev_long",
                    "rule_before",
                    "rule_after",
                    "noisy_sent",
                    "jev_sent",
                    "kev_sent",
                    "full_sent",
                ]
            )
            for r in rows:
                w.writerow(
                    [
                        r["i"],
                        r["source"],
                        r["criterion"],
                        r["draft"]["model"],
                        r["raw"],
                        r["before"],
                        r["before_reason"],
                        r["review"]["answer"],
                        r["after"],
                        r["after_reason"],
                        r["other_before"],
                        r["other_after"],
                        *[
                            max(r[m]["scores"].values())
                            for m in ["jev", "kev", "kev_long"]
                        ],
                        int(closed(r["source"], r["raw"])),
                        int(closed(r["source"], r["review"]["answer"])),
                        *[
                            int(route(r, m, True)[0])
                            for m in ["noisy", "jev", "kev", "full"]
                        ],
                    ]
                )
