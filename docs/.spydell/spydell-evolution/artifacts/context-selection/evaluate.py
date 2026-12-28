"""Reproduce the selection tables locally. No requests to the providers."""

import csv
import json
import math
import random
import statistics
import time
from pathlib import Path

from rank import bm25, order, requests, sha

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / (name + ".json")).read_text())


def durations(seconds):
    return {
        "mean_s": round(statistics.mean(seconds), 6),
        "median_s": round(statistics.median(seconds), 6),
        "p95_s": round(sorted(seconds)[math.ceil(0.95 * len(seconds)) - 1], 6),
    }


def digest_cards(c):
    return [{"ref": a["ref"], "text": a["text"]} for a in c]


def lexical(q, pool):
    return [pool[i]["ref"] for i in order(bm25(q, [x["text"] for x in pool]))]


def latest(pool):
    return sorted(pool, key=lambda c: -c["stage"])[:12]


def select(r, k, v):
    assert v["request"] == sha(requests(r)[k == "leader"])
    if k == "leader":
        assert v["source"] == "go" and v["cost"] == 0 and v["model"] == "gpt-6-luna"
        ix = [j - 1 for j in json.loads(v["answer"])]
    else:
        assert v["model"].startswith("typesafe/jev-1.16") and len(v["scores"]) == len(
            r["cards"]
        )
        assert abs(v["cost"] - v["input"] * 0.000000021) < 1e-10
        ix = order(v["scores"])[:3]
    assert len(set(ix)) == len(ix) == 3 and min(ix) >= 0 and max(ix) < len(r["cards"])
    return [r["cards"][i]["ref"] for i in ix]


def calculate():
    cli = read("cli")
    assert len(cli) == 90 and all(x["refs"] == x["links"] and not x["rc"] for x in cli)
    links = {
        x["pkg"] + "/" + x["tid"]: [x["pkg"] + ":" + str(j) for j in x["links"]]
        for x in cli
    }
    assert len(links) == len(cli)
    totals = {
        "cli": dict(
            tasks=len(cli),
            links=sum(map(len, links.values())),
            unique=len(set().union(*links.values())),
            complete=sum(x["complete"] for x in cli),
            **durations([x["seconds"] for x in cli]),
        )
    }
    rec = [
        json.loads(line) for line in (HERE / "receipts.jsonl").read_text().splitlines()
    ]
    bykey = {(v["track"], v["method"], v["i"]): v for v in rec}
    assert len(bykey) == len(rec) == 272
    assert len({v["receipt"] for v in rec if v["method"] == "jev"}) == 137
    used = set()
    rows = []
    budgets = []

    def add(group, r, k, pick, pool, sec=0, v=None):
        truth = set(r["gold"])
        assert len(set(pick)) == min(3, len(pool)) and set(pick) <= set(pool)
        common = truth.intersection(pick)
        rows.append(
            {
                "group": group,
                "task": r["task"],
                "method": k,
                "total": len(truth),
                "available": len(truth.intersection(pool)),
                "found": len(common),
                "complete": int(truth <= set(pick)),
                "first": int(pick[0] in truth),
                "same_document": int(
                    any(a.split(":")[0] == b.split(":")[0] for a in truth for b in pick)
                ),
                "gold": " ".join(r["gold"]),
                "selected": " ".join(pick),
                "missed": " ".join(sorted(truth - common)),
                "seconds": sec,
                "usd": float(v.get("tariff", v["cost"])) if v else 0,
                "paid": float(v["cost"]) if v else 0,
                "allowance": float(v.get("allowance", 0)) if v else 0,
                "input": v["input"] if v else 0,
                "output": v["output"] if v else 0,
            }
        )

    def models(group, r, track, i, keys=("jev", "leader")):
        refs = [x["ref"] for x in r["cards"]]
        assert len(set(refs)) == len(refs)
        for k in keys:
            key = track, k, i
            v = bykey[key]
            used.add(key)
            add(group, r, k, select(r, k, v), refs, v["seconds"], v)

    def auto(group, r, k, pool):
        start = time.perf_counter()
        pick = lexical(r["query"], pool)
        sec = time.perf_counter() - start
        add(group, r, k, pick[:3], pick[:12], sec)
        return pick

    scoped = {r["task"]: (j, r) for j, r in enumerate(read("scoped"))}
    alt = {r["task"]: (j, r) for j, r in enumerate(read("natural"))}
    for track in ("context", "experience"):
        bank = read(track + "-pool")
        assert len(bank) == len({x["ref"] for x in bank})
        for i, r in enumerate(read(track)):
            pool = [x for x in bank if x.get("stage", -1) < r.get("stage", 0)]
            lookup = {c["ref"]: c["text"] for c in pool}
            ranks = auto(track, r, "bm25", pool)
            assert [ranks.index(a) + 1 for a in r["gold"]] == r["full_ranks"]
            assert all(lookup[c["ref"]] == c["text"] for c in r["cards"])
            if track == "context":
                assert links[r["task"]] == r["gold"]
                assert set(r["gold"]) <= {a["ref"] for a in r["cards"]}
                auto("forced", r, "bm25_12", r["cards"])
                models("forced", r, track, i)
                scope = auto(
                    "scoped",
                    r,
                    "bm25_pkg",
                    [
                        c
                        for c in pool
                        if c["ref"].split(":")[0] == r["task"].split("/")[0]
                    ],
                )
                if len(scope) > 3:
                    j, s = scoped[r["task"]]
                    assert s["query"] == r["query"] and s["gold"] == r["gold"]
                    assert all(lookup[c["ref"]] == c["text"] for c in s["cards"])
                    assert sorted(x["ref"] for x in s["cards"]) == sorted(scope[:12])
                    models("scoped", s, "scoped", j)
                else:
                    for k in ("jev", "leader"):
                        add("scoped", r, k, scope, scope)
                j, s = alt.get(r["task"], (i, r))
                assert s["query"] == r["query"] and s["gold"] == r["gold"]
                assert all(lookup[c["ref"]] == c["text"] for c in s["cards"])
                assert sorted(x["ref"] for x in s["cards"]) == sorted(ranks[:12])
                models(track, s, "natural" if s is not r else track, j)
            else:
                assert sorted(x["ref"] for x in r["cards"]) == sorted(ranks[:12])
                models(track, r, track, i)
                s = read("recent")[i]
                cards = digest_cards(latest(pool))
                random.Random(113 + i).shuffle(cards)
                assert s == dict(r, cards=cards)
                auto("recent", s, "bm25_recent", latest(pool))
                models("recent", s, "recent", i)
                rev = dict(s, cards=list(reversed(cards)))
                models("reverse", rev, "reverse", i, ("jev",))
                for label, case, p in [
                    ("experience", r, pool),
                    ("recent", s, latest(pool)),
                    ("reverse", rev, latest(pool)),
                ]:
                    v = bykey[label, "jev", i]
                    options = {
                        "jev": [case["cards"][j]["ref"] for j in order(v["scores"])]
                    }
                    if label != "reverse":
                        options["bm25"] = lexical(case["query"], p)
                    for method, ids in options.items():
                        for limit in (3, 4, 6, 8, 12):
                            selection = set(ids[:limit])
                            budgets.append(
                                {
                                    "group": label,
                                    "method": method,
                                    "limit": limit,
                                    "found": len(selection.intersection(r["gold"])),
                                    "complete": int(set(r["gold"]) <= selection),
                                    "chars": sum(len(lookup[key]) for key in selection),
                                }
                            )
                cards = digest_cards(pool)
                random.Random(113 + i).shuffle(cards)
                if i not in (9, 13):
                    models("wide", dict(r, cards=cards), "wide", i, ("leader",))
    assert used == set(bykey)
    for group in dict.fromkeys(r["group"] for r in rows):
        totals[group] = {}
        subset = [x for x in rows if x["group"] == group]
        for k in dict.fromkeys(r["method"] for r in subset):
            a = [x for x in subset if x["method"] == k]
            stats = {
                col: round(sum(x[col] for x in a), 10)
                for col in (
                    "total",
                    "available",
                    "found",
                    "complete",
                    "first",
                    "same_document",
                    "usd",
                    "paid",
                    "allowance",
                    "input",
                    "output",
                )
            }
            totals[group][k] = dict(
                n=len(a),
                calls=sum(bool(x["input"]) for x in a),
                **stats,
                **durations([x["seconds"] for x in a]),
            )
    totals["billed"] = {
        k: {
            "n": len(a),
            "usd": round(sum(float(x.get("tariff", x["cost"])) for x in a), 10),
            "paid": round(sum(x["cost"] for x in a), 10),
            "allowance": round(sum(float(x.get("allowance", 0)) for x in a), 10),
        }
        for k in ("jev", "leader")
        for a in [[v for v in rec if v["method"] == k]]
    }
    with (HERE / "budget.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["group", "method", "limit", "found", "complete", "chars"])
        for g, k, n in dict.fromkeys(
            (b["group"], b["method"], b["limit"]) for b in budgets
        ):
            subset = [
                b for b in budgets if (b["group"], b["method"], b["limit"]) == (g, k, n)
            ]
            assert len(subset) == 14
            writer.writerow(
                [g, k, n]
                + [
                    sum(b[col] for b in subset)
                    for col in ("found", "complete", "chars")
                ]
            )
    return totals, rows


if __name__ == "__main__":
    result, rows = calculate()
    (HERE / "metrics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    with (HERE / "comparison.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(result["cli"], result["billed"])
    for g, data in result.items():
        if g in ("cli", "billed"):
            continue
        for k, t in data.items():
            print(
                g,
                k,
                *[
                    t[c]
                    for c in (
                        "n",
                        "total",
                        "available",
                        "found",
                        "complete",
                        "first",
                        "same_document",
                        "usd",
                        "mean_s",
                        "p95_s",
                    )
                ],
            )
