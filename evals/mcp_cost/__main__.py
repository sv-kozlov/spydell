"""Offline evaluation of compact MCP schemas and paired usage logs."""

import argparse
import asyncio
import json
import sys
from importlib.metadata import version
from pathlib import Path

from . import experiment, schemas


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def ledger(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    capture = commands.add_parser("capture", help="collect tools/list over local stdio")
    capture.add_argument("build")
    capture.add_argument("directory", type=Path)
    capture.add_argument("--python", default=sys.executable)
    compare = commands.add_parser("schemas", help="measure saved definitions using o200k_base")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("candidate", type=Path)
    compare.add_argument("--startup-proof", default="", help="reference to independent startup audit")
    schedule = commands.add_parser("schedule", help="emit the paired schedule in JSONL")
    schedule.add_argument("plan", type=Path)
    report = commands.add_parser("report", help="reconcile client, dialogue and acceptance logs")
    report.add_argument("directory", type=Path)
    report.add_argument("--operations-proof", default="", help="reference to passed operation checks")
    args = parser.parse_args()
    if args.action == "capture":
        result = asyncio.run(schemas.capture(args.build, args.directory.resolve(), args.python))
    elif args.action == "schemas":
        import tiktoken

        codec = tiktoken.get_encoding("o200k_base")
        result = schemas.compare(
            load(args.baseline),
            load(args.candidate),
            args.startup_proof,
            lambda s: len(codec.encode_ordinary(s)),
        )
        result.update(encoding=codec.name, tiktoken=version("tiktoken"))
    elif args.action == "schedule":
        for row in experiment.schedule(load(args.plan)):
            print(schemas.serialize(row))
        return 0
    else:
        directory = args.directory
        result = experiment.report(
            load(directory / "plan.json"),
            ledger(directory / "results.jsonl"),
            ledger(directory / "dialogue.jsonl"),
            ledger(directory / "client.jsonl"),
            args.operations_proof,
        )
    print(schemas.serialize(result))
    return 0 if args.action == "capture" or result.get("within_limit") or result.get("verified") else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, ImportError, AttributeError) as error:
        print(schemas.serialize({"verified": False, "issue": str(error)}))
        sys.exit(2)
