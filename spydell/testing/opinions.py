"""Public statements attached to one acceptance selection. Never grant permissions."""

from ..formats import decode_json
from .inputs import local
from .schema import fields, items, require

KINDS = (
    "content",
    "independent",
    "qa",
    "owner",
    "release",
    "risk",
    "monitoring",
    "rollback",
    "revisit",
)


def notes(project, args):
    if "review" not in args:
        return {}
    path = local(project.root, args["review"])
    require(path.is_file() and path.stat().st_size <= 1_000_000, "review")
    data = decode_json(path.read_text())
    fields(data, "review", "revision build findings decisions")
    for key in ("revision", "build"):
        require(data.pop(key) == args[key], "review." + key)
    return data


def check_notes(packet, summary):
    seen = set()
    for _, record in items(packet["decisions"], "decisions", empty=True):
        names = "kind actor outcome basis"
        fields(record, "decision", names, texts=names)
        key = record["kind"]
        require(key in KINDS and key not in seen, "decision.kind")
        seen.add(key)
    failed = {
        (r["check_id"], r["run_id"], r["attempt_id"], r.get("step_id"))
        for r in summary["obligations"]
        if r["status"] == "failed"
    }
    ids = set()
    for _, record in items(packet["findings"], "findings", empty=True):
        names = "id check_id run_id attempt_id owner impact retest"
        fields(record, "finding", names, "step_id", texts=names + " step_id")
        key = tuple(
            record.get(k) for k in ("check_id", "run_id", "attempt_id", "step_id")
        )
        require(key in failed and record["id"] not in ids, "finding")
        ids.add(record["id"])
