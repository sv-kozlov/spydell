"""CLI and MCP inputs for the portable journal."""

import argparse
import sys
from pathlib import Path

from . import history
from .formats import decode_json

FILTERS = ("initiative", "change", "kind", "subject", "type", "slice", "repo")
TEXT = {"type": "string", "minLength": 1}
EVENT = {"type": "object", "description": "Portable spydell.event/v1 record with initiative, kind, summary and typed refs"}
ACTIONS = ("new", "preview", "list", "show", "check", "merge", "trailers")
QUERY = {
    "type": "object", "required": ["action"], "additionalProperties": False,
    "properties": {"action": {"type": "string", "enum": list(ACTIONS)},
                   **dict.fromkeys((*FILTERS, "ref", "code_ref", "id", "left", "right"), TEXT),
                   "event": EVENT, "navigate": {"type": "boolean"},
                   "ids": {"type": "array", "items": TEXT, "minItems": 1},
                   "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                   "offset": {"type": "integer", "minimum": 0}},
}
RECORD = {"type": "object", "required": ["event"], "additionalProperties": False, "properties": {"event": EVENT}}


def configure(commands):
    group = commands.add_parser("history", help="Portable planning events and optional Git navigation")
    sub = group.add_subparsers(dest="action", required=True)
    sub.add_parser("new", help="Generate an event ID without writing")
    for action in ("preview", "record"):
        cmd = sub.add_parser(action)
        cmd.add_argument("--event", required=True, help="Event JSON or - for stdin. Record the event from preview.")
    for action in ("list", "show", "check"):
        cmd = sub.add_parser(action, argument_default=argparse.SUPPRESS)
        cmd.add_argument("--ref", help="Read only this revision instead of local files")
        cmd.add_argument("--navigate", action="store_true", help="Read Git trailers and event additions")
        cmd.add_argument("--code-ref", help="Also search this ref of a separate --root")
        cmd.add_argument("--repository", action="append", help="Additional local code repository ALIAS=PATH@REF")
        if action == "show":
            cmd.add_argument("id")
        if action == "list":
            for name in FILTERS:
                cmd.add_argument("--" + name)
            cmd.add_argument("--limit", type=int)
            cmd.add_argument("--offset", type=int)
    check = sub.add_parser("merge", help="Compare two committed histories from their merge base")
    check.add_argument("--left", default="HEAD")
    check.add_argument("--right", required=True)
    group = commands.add_parser("commit", help="Render optional trailers without modifying Git")
    trailers = group.add_subparsers(dest="action", required=True).add_parser("trailers")
    trailers.add_argument("ids", nargs="+")


def execute(project, action, **args):
    if "event" in args:
        text = args["event"]
        payload = decode_json(sys.stdin.read(65537) if text == "-" else text)
        args["event"] = payload.get("event", payload) if isinstance(payload, dict) else payload
    for value in args.pop("repository", []):
        alias, _, location = value.partition("=")
        path, sep, ref = location.rpartition("@")
        folder = Path(path).resolve(strict=True)
        repos = args.setdefault("repositories", {})
        if not path or not sep or not (folder / ".git").exists() or alias in repos:
            raise ValueError("Укажите отдельный репозиторий ALIAS=PATH@REF")
        repos[alias] = (folder, ref)
    return history.run(project, action, **args)
