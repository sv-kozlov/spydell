"""Recheck archived output locally with python3 -m evals.interview_answer."""

import json
import re
from collections import Counter
from pathlib import Path

from evals.interview_parameters import differences
from skills.spydell.scripts.questions import plan

HERE = Path(__file__).resolve().parent
RECEIPTS = HERE.parent / "docs/.spydell/spydell-evolution/artifacts/interview-answer.jsonl"


def verify():
    cases = {}
    for suite, suffix in (("main", ""), ("stress", "-stress")):
        path = HERE / f"interview-answer{suffix}.json"
        for item in json.loads(path.read_text(encoding="utf-8")):
            cases[suite, item["id"]] = item

    rows = {}
    for line in RECEIPTS.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        key = row["suite"], row["case"], row["model"], row["variant"]
        if key in rows:
            raise ValueError(f"Duplicate row {key}")
        rows[key] = row
    models = sorted({key[2] for key in rows})
    counts = Counter()
    for (suite, case), item in cases.items():
        for model in models:
            key = suite, case, model
            if suite == "main":
                row = rows.pop((*key, "plan"))
                call, = json.loads(row["answer"])
                args = json.loads(call["arguments"])
                if call["name"] != "execute" or args["operation"] != "question_plan":
                    raise ValueError(f"Unexpected operation {key}")
                data = args["plan"]
                result = plan(data)
                if result != row["result"] or differences(item["plan"], data) != row["issues"]:
                    raise ValueError(f"Changed calculation {key}")
            else:
                result = plan(item["plan"])
            if result["answer"] != ", ".join(map(str, result["sizes"])):
                raise ValueError(f"Changed rendering {key}")
            counts[suite, "total"] += 1
            counts[suite, "direct"] += result["sizes"] == item["sizes"]
            for variant in ("control", "copy"):
                row = rows.pop((*key, variant))
                text = row["answer"]
                valid = row["state"] == "stop" and re.fullmatch(r"\d+(?:\s*,\s*\d+)*", text.strip())
                numbers = list(map(int, text.split(","))) if valid else []
                checks = {"exact": row["state"] == "stop" and text == result["answer"],
                          "faithful": numbers == result["sizes"], "correct": numbers == item["sizes"]}
                for field, value in checks.items():
                    if row[field] != value:
                        raise ValueError(f"Changed verdict {key} {variant} {field}")
                    counts[suite, variant, field] += value
    if rows or len(models) != 3:
        raise ValueError("Unexpected coverage")
    return counts


if __name__ == "__main__":
    for key, value in sorted(verify().items()):
        print(*key, value)
