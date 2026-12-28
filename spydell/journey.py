"""Check explicit journey states and links without guessing intent from prose."""

from collections import Counter
import re

from .workflow_tables import records


ASYNC = ("accepted", "waiting", "resume", "reconcile", "retry", "exhausted")
FIELDS = ("id", "mode", "result", "ui", "screen", "qa", *ASYNC)


def _rows(markdown):
    for row in records(markdown, {"id","mode"}):
        yield {key: value for key, value in row.items() if key in FIELDS}


def _present(value):
    return (isinstance(value, str) and value.strip().casefold() not in
            {"", "-", "—", "tbd", "?", "unknown", "неизвестно", "n/a"}
            and not re.fullmatch(r"<.*>", value.strip()))


def check(args):
    if ("steps" in args) == ("markdown" in args):
        raise ValueError("Передайте steps или markdown")
    steps = args.get("steps") if "steps" in args else list(_rows(args["markdown"]))
    if not steps:
        return dict(complete=False, issues=[{"missing": ["steps"]}], authorized=False)
    if any(not isinstance(s, dict) or set(s).difference(FIELDS)
           or any(not isinstance(v, str) and not (k == "ui" and type(v) is bool)
                  for k,v in s.items()) for s in steps):
        raise ValueError("Проверьте поля шага CJM")
    ids = Counter(s.get("id", "").strip() for s in steps)
    catalogs = {}
    for key in ("screens", "cases"):
        if key in args:
            if not all(_present(v) for v in args[key]):
                raise ValueError(f"Недопустимый ID в {key}")
            catalogs[key] = set(args[key])
    issues = []
    for pos, step in enumerate(steps, 1):
        key = step.get("id", "").strip()
        mode = step.get("mode", "").strip()
        required = ["id", "result", "qa"]
        missing = []
        if mode == "async":
            required.extend(ASYNC)
            if _present(step.get("accepted")) and step["accepted"].strip() == step.get("result","").strip():
                missing.append("distinct_result")
        elif mode != "sync":
            missing.append("mode")
        ui = step.get("ui")
        if ui in (True, "yes", "true"):
            required.append("screen")
        elif ui not in (False, "no", "false"):
            missing.append("ui")
        missing.extend(field for field in required if not _present(step.get(field)))
        item = dict(row=pos, id=key, missing=missing)
        if key and ids[key] > 1:
            item["duplicate"] = True
        for field, catalog in (("screen", "screens"), ("qa", "cases")):
            if not _present(step.get(field)):
                continue
            refs = {ref.strip() for ref in step[field].split(",")}
            if not all(_present(ref) for ref in refs):
                missing.append(field)
            elif catalog in catalogs and (unknown := sorted(refs - catalogs[catalog])):
                item["unknown_" + field] = unknown
        if missing or len(item) > 3:
            issues.append(item)
    return dict(complete=not issues, steps=len(steps), issues=issues, authorized=False,
                checked_catalogs=sorted(catalogs), scope="structure")
