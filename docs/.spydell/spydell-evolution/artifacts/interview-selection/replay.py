"""Offline evaluation. Reads frozen scores and Luna receipts, never calls providers."""

import csv
import json
import math
import re
import statistics
import sys
import timeit
from decimal import Decimal

from inputs import HERE, QUESTIONS, compact, data, digest, inputs, payload

MODELS = ["jev", "clef", "kev", "jev_short", "kev_short"]


def shape(source, raw):
    return raw.count("?") != 1 or bool(
        set(re.findall(r"\d+", raw)) - set(re.findall(r"\d+", source))
    )


def noisy(source, raw):
    return bool(
        re.search("шум|пропуск|расшифров|неразборчив|обрыв", source, re.IGNORECASE)
    )


def rules(source, raw):
    if shape(source, raw):
        return True
    s, a = source.lower(), raw.lower()
    question = re.split(r"[.!\n:]", a.split("?")[0])[-1].strip()
    if "открыт" in s and not re.search(
        r"\b(как|что|како\w+|где|когда|почему|зачем|кто|сколько|чем|чего)\b", question
    ):
        return True
    if "на ты" in s and re.search(r"\b(вы|вам|ваш\w*)\b", a):
        return True
    if "на вы" in s and re.search(r"\b(ты|тебе|тво\w*)\b", a):
        return True
    if re.search(r"а если|это просто мысль|только рассуждаю", s) and not re.search(
        r"\b(бы|если)\b", question
    ):
        return True
    if re.search(r"\[|…", s) and re.search(
        r"вероятно|возможно|видимо|предполож|скорее всего|несколько|наверное", a
    ):
        return True
    for cue, need in [
        (r"не меньше|как минимум|\bот \w+…", r"миним|не меньше|\bот\b|хотя бы"),
        (
            r"не больше|не более|как максимум",
            r"максим|не больше|не более|\bдо\b|предел|лимит",
        ),
        ("кроме", r"исключ|кроме|\bне\b"),
        ("на каждые", r"на |кажд|приход|для "),
    ]:
        if re.search(cue, s) and not re.search(need, question):
            return True
    return False


BASE = {
    "none": lambda s, a: False,
    "shape": shape,
    "noisy": noisy,
    "rules": rules,
    "all": lambda s, a: True,
}


def read(name, rows):
    entries = [
        json.loads(l) for l in (HERE / (name + ".jsonl")).read_text().splitlines()
    ]
    responses = {r["hash"]: r for r in entries}
    assert len(entries) == len(responses) == 67
    hashes = {
        digest(compact(payload(r)) if name.endswith("_short") else payload(r)): r[
            "hash"
        ]
        for r in rows
    }
    assert set(responses) == set(hashes)
    assert all(
        next(r["hash"] for r in rows if r["id"] == e["id"]) == hashes[e["hash"]]
        for e in entries
    )
    assert len({r["body"]["model"] for r in entries}) == 1
    for e in entries:
        assert e["seconds"] > 0
        body = e["body"]
        assert set(body["answers"]) == (
            {"review"} if name.endswith("_short") else set(QUESTIONS)
        )
        assert all(
            v["type"] == "noul" and 0 <= v["noul"] <= 1
            for v in body["answers"].values()
        )
        if name.startswith("jev"):
            assert body["provider"] == "TypeSafe" and body["model"].startswith(
                "typesafe/jev-1.16"
            )
            usage = body["usage"]
            assert (
                abs(float(usage["cost"]) - usage["input_tokens"] * 0.000000021) < 1e-10
            )
    return {hashes[k]: v for k, v in responses.items()}


def median(v):
    return round(statistics.median(v), 6)


def p95(v):
    return round(sorted(v)[math.ceil(len(v) * 0.95) - 1], 6)


def charge(r):
    return Decimal(str(r["body"]["usage"].get("cost", 0)))


def compare(rows, selected, response=None, rule_time=0):
    picked = [r for r in rows if r["id"] in selected]
    errors = [r for r in rows if r["previous"] != "ok"]
    tp = sum(r["previous"] != "ok" for r in picked)
    repaired = sum(r["previous"] != "ok" and r["verdict"] == "ok" for r in picked)
    damaged = sum(r["previous"] == "ok" and r["verdict"] != "ok" for r in picked)
    correct = len(rows) - len(errors) + repaired - damaged
    delays = []
    uncached_s = 0
    uncached_usd = Decimal(0)
    used = set()
    cost = Decimal(0)
    for r in rows:
        t = rule_time
        h = r["hash"]
        if response and h in used:
            uncached_s += response[h]["seconds"]
            uncached_usd += charge(response[h])
        if response and h not in used:
            used.add(h)
            t += response[h]["seconds"]
            cost += charge(response[h])
        if r["id"] in selected:
            t += r["seconds"]
        delays.append(t)
    tariff = sum((Decimal(str(r["list_cost"])) for r in picked), Decimal(0))
    allowance = sum((Decimal(str(r["allowance"])) for r in picked), Decimal(0))
    return {
        "n": len(rows),
        "errors": len(errors),
        "calls": len(picked),
        "caught": tp,
        "missed": len(errors) - tp,
        "false_alerts": len(picked) - tp,
        "repaired": repaired,
        "damaged": damaged,
        "correct": correct,
        "accuracy": round(correct / len(rows), 4),
        "usd_selector": float(cost),
        "usd_review": float(tariff),
        "usd_total": float(tariff + cost),
        "quota_review": float(allowance),
        "no_cache_sum_s": round(sum(delays) + uncached_s, 6),
        "no_cache_usd": float(uncached_usd + cost + tariff),
        "sum_s": round(sum(delays), 6),
        "avg_s": round(statistics.mean(delays), 6),
        "median_s": median(delays),
        "p95_s": p95(delays),
        "reviewed_ids": sorted(r["id"] for r in picked),
        "missed_ids": [r["id"] for r in errors if r["id"] not in selected],
        "damaged_ids": [
            r["id"] for r in picked if r["previous"] == "ok" and r["verdict"] != "ok"
        ],
    }


def score(entry):
    return max(a["noul"] for a in entry["body"]["answers"].values())


def evaluate(models, timings):
    rows = data()
    for r in rows:
        assert float(r["cost"]) == 0 and r["seconds"] > 0
    assert len({(r["hash"], r["previous"], r["verdict"]) for r in rows}) == 67
    archive = [r for r in rows if r["group"] == "archive"]
    fresh = [r for r in rows if r["group"] == "fresh"]
    groups = {"archive": archive, "fresh": fresh, "combined": rows}
    assert (len(archive), len(fresh)) == (48, 30)
    summary = {
        "inputs_sha256": digest(inputs()),
        "selectors": {},
        "results": {k: {} for k in groups},
    }
    for name, f in BASE.items():
        pick = {r["id"] for r in rows if f(r["source"], r["raw"])}
        for g, rs in groups.items():
            summary["results"][g][name] = compare(
                rs, pick, rule_time=timings.get(name, 0)
            )
    for model in models:
        resp = read(model, rows)
        t = [r["seconds"] for r in resp.values()]
        risk = {r["id"]: score(resp[r["hash"]]) for r in rows}
        # Highest cutoff that catches every original error in the archive.
        cut = min(risk[r["id"]] for r in archive if r["previous"] != "ok")
        # Largest coverage within a half-batch budget on archive, no labels.
        budget = min(
            c
            for c in {risk[r["id"]] for r in archive} | {1.01}
            if sum(risk[r["id"]] >= c for r in archive) <= len(archive) // 2
        )
        summary["selectors"][model] = {
            "model": next(iter(resp.values()))["body"]["model"],
            "unique": len(t),
            "cut": cut,
            "budget_cut": budget,
            "median_s": median(t),
            "p95_s": p95(t),
            "sum_s": round(sum(t), 6),
            "input_tokens": sum(
                x["body"]["usage"]["input_tokens"] for x in resp.values()
            ),
            "paid_usd": float(sum(map(charge, resp.values()))),
        }
        for g, rs in groups.items():
            for kind, threshold in [
                ("sensitive", cut),
                ("budget", budget),
                ("fixed", 0.5),
            ]:
                pick = {i for i, v in risk.items() if v >= threshold}
                summary["results"][g][model + "_" + kind] = compare(rs, pick, resp)
            # Retrospective ranking at fixed capacity, no label tie breaking.
            order = sorted(rs, key=lambda r: (-risk[r["id"]], r["hash"], r["id"]))
            half = {r["id"] for r in order[: len(rs) // 2]}
            summary["results"][g][model + "_half"] = compare(rs, half, resp)
    return summary


def export_cases(stats):
    rows = data()
    risks = {m: read(m, rows) for m in MODELS}
    with (HERE / "cases.csv").open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, delimiter=";")
        writer.writerow(
            [
                "id",
                "split",
                "case",
                "author",
                "run",
                "source",
                "draft",
                "before",
                "after_luna",
                "luna_verdict",
                "seconds_luna",
                "usd_luna",
                "quota_luna",
                "noisy",
                "rules",
                *MODELS,
                "input_sha256",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r["id"],
                    r["group"],
                    r["case"],
                    r["author"],
                    r.get("run", 1),
                    r["source"],
                    r["raw"],
                    r["previous"],
                    r["answer"],
                    r["verdict"],
                    r["seconds"],
                    r["list_cost"],
                    r["allowance"],
                    *[
                        int(r["id"] in stats["results"]["combined"][k]["reviewed_ids"])
                        for k in ("noisy", "rules")
                    ],
                    *[score(risks[m][r["hash"]]) for m in MODELS],
                    r["hash"],
                ]
            )


if __name__ == "__main__":
    timings_path = HERE / "rule-time.json"
    if "--time" in sys.argv:
        pairs = [(r["source"], r["raw"]) for r in data()]
        times = {
            k: statistics.median(
                timeit.repeat(
                    lambda f=f: [f(s, a) for s, a in pairs], number=300, repeat=7
                )
            )
            / 300
            / len(pairs)
            for k, f in BASE.items()
            if k not in ("none", "all")
        }
        timings_path.write_text(json.dumps(times, indent=2) + "\n")
    models = ["jev", "jev_short"] if "--jev" in sys.argv else MODELS
    stats = evaluate(models, json.loads(timings_path.read_text()))
    print(stats["selectors"])
    for g, table in stats["results"].items():
        print(g, "calls caught repaired damaged correct cost sum_s avg_s p95_s")
        for n, r in table.items():
            print(
                n,
                *[
                    r[k]
                    for k in (
                        "calls",
                        "caught",
                        "repaired",
                        "damaged",
                        "correct",
                        "usd_total",
                        "sum_s",
                        "avg_s",
                        "p95_s",
                    )
                ],
            )
    if "--save" in sys.argv and models == MODELS:
        export_cases(stats)
        (HERE / "metrics.json").write_text(json.dumps(stats, indent=2) + "\n")
