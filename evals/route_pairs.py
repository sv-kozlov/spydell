"""Paired routing in isolated Codex sessions, using the original routing prompt."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import random
import shutil
import tempfile

if __package__:
    from . import run_routing as routing
    from .compare_sessions import MODEL, turn
else:
    import run_routing as routing
    from compare_sessions import MODEL, turn


def names(entries):
    return {k: "skills/" + k + "/SKILL.md" for k in entries}


def catalog(root, suite):
    return routing.descriptions(root), (root / suite["project_rules"]).read_text()


def observe(context, competitors, question):
    skills, rules = context
    message = routing.prompt(skills, competitors, rules, question)
    with tempfile.TemporaryDirectory() as work:
        result = turn(Path(work), message, "standard", Path(shutil.which("codex")))
    answer = result.get("answer", "").strip().strip('`*" .')
    valid = (
        result.get("exit") == 0
        and bool(result.get("usage"))
        and answer in {*skills, *competitors, "none"}
        and not result.get("calls")
    )
    return dict(
        prompt=hashlib.sha256(message.encode()).hexdigest(),
        model=MODEL,
        answer=answer[:100] if valid else "?",
        seconds=result["seconds"],
        usage=result.get("usage"),
        exit=result.get("exit"),
        error=result.get("error"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument(
        "--names-only",
        action="store_true",
        help="Simulate a catalog without descriptions",
    )
    args = parser.parse_args()
    base = routing.ROOT
    suite = json.loads((base / "evals/routing.json").read_text())
    if suite != json.loads((args.before / "evals/routing.json").read_text()):
        parser.error("Original suite differs")
    extra = json.loads((base / "evals/routing-extra.json").read_text())
    cases = suite["cases"] + extra["cases"]
    assert len({x["prompt"] for x in cases}) == len(cases)
    catalogs = [catalog(root, suite) for root in (args.before, base)]
    if args.names_only:
        catalogs = [(names(skills), rules) for skills, rules in catalogs]
        suite["competitors"] = names(suite["competitors"])
    order = list(range(len(cases)))
    random.Random(5513).shuffle(order)

    def pair(i):
        case = cases[i]
        rows = [None, None]
        for j in (i % 2, 1 - i % 2):
            rows[j] = observe(catalogs[j], suite["competitors"], case["prompt"])
        return dict(
            id=i + 1,
            names_only=args.names_only,
            suite="original" if i < len(suite["cases"]) else "extra",
            expect=case["expect"],
            before=rows[0],
            candidate=rows[1],
        )

    with args.out.open("x") as out, ThreadPoolExecutor(args.jobs) as pool:
        for record in pool.map(pair, order):
            print(json.dumps(record, ensure_ascii=False), file=out, flush=True)


if __name__ == "__main__":
    main()
