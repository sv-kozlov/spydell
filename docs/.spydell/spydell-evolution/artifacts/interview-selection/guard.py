"""Exploratory post-hoc check, separate from the primary comparison."""

import json
import re

from replay import HERE, compare, data, read


def closed(source, answer):
    requested = re.search(r"открыт\w*\s+вопрос", source, re.IGNORECASE)
    question = re.split(r"[.!\n:]", answer.partition("?")[0])[-1]
    return bool(requested and re.search(r"\b(или нет|ли)\b", question, re.IGNORECASE))


def examine(stats):
    rows = data()
    responses = read("jev", rows)
    tests = {}
    for group, methods in stats["results"].items():
        subset = [r for r in rows if group == "combined" or group == r["group"]]
        tests[group] = {}
        for name in ("all", "noisy", "jev_fixed"):
            picked = set(methods[name]["reviewed_ids"])
            picked.update(r["id"] for r in subset if closed(r["source"], r["raw"]))
            restore = {
                r["id"]
                for r in subset
                if r["id"] in picked
                and not closed(r["source"], r["raw"])
                and closed(r["source"], r["answer"])
            }
            after = [
                dict(r, verdict=r["previous"]) if r["id"] in restore else r
                for r in subset
            ]
            result = compare(after, picked, responses if name == "jev_fixed" else None)
            tests[group][name] = dict(
                restored=sorted(restore),
                **{k: result[k] for k in ("calls", "correct", "usd_total", "avg_s")},
            )
    return tests


if __name__ == "__main__":
    print(
        json.dumps(examine(json.loads((HERE / "metrics.json").read_text())), indent=2)
    )
