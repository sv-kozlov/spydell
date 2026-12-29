"""Shared dashboard records and metrics for the live server and offline snapshots."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil

from . import dashboard_cache as cache, readiness, trace
from .dashboard_tasks import tasks
from .state import Project

if (Path(__file__).parent / "doc_checks.py").is_file():
    from . import doc_checks as check
else:
    from skills.spydell.scripts import check

TEMPLATE = Path(__file__).parent / "assets/dashboard.html"
PLACEHOLDER = '"__SPYDELL_DATA__"'
FORMAT_VERSION = 1

BACKTICK = re.compile(r"`([A-Za-z0-9][A-Za-z0-9._-]+)`")
DROPPED = re.compile(r"^(?:поглощ[её]н|отмен[её]н|замен[её]н|исключ[её]н|dropped|cancelled|canceled)\b", re.I)
PLANNING = ("proposal", "specs", "design", "tasks")
GATES = (("proposal", "proposal"), ("specs", "specs"), ("qaPlan", "qa-plan"), ("design", "design"), ("tasks", "tasks"))
STAGE = {"planned": 0, "candidate": 0, "needs-decision": 0, "ready-for-spec": 0, "specifying": 1,
         "ready-for-build": 2, "in-progress": 3, "tasks-complete": 3, "implemented": 3, "accepted": 4, "archived": 5, "dropped": -1}
CLOSED = {"accepted", "archived", "dropped"}
ACTIVE = {"specifying", "ready-for-build", "in-progress", "tasks-complete", "implemented"}


def read(path):
    return path.read_text(encoding="utf-8") if path and path.exists() else ""


def first_lines(text, limit=400):
    text = "\n".join(line for line in text.strip().splitlines() if not line.startswith("<"))
    return text[:limit].strip()


def pct(part, total):
    return round(part * 100 / total) if total else 0


def find_roots(set_dir, roots):
    if roots:
        return [Path(root).expanduser().resolve() for root in roots]
    for parent in [set_dir, *set_dir.parents]:
        if (parent / "openspec" / "changes").is_dir():
            return [parent]
    return []


def locate_change(name, roots):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name) or name == "archive":
        return None, None, False
    for root in roots:
        changes = root / "openspec" / "changes"
        if (changes / name).is_dir():
            return root, changes / name, False
        archived = sorted(p for p in (changes / "archive").glob(f"????-??-??-{name}") if p.is_dir())
        if archived:
            return root, archived[-1], True
    return None, None, False


def cli_status(root, name, info):
    """Use the same installed reader for optional OpenSpec checks in exports."""
    try:
        snapshot = Project(root).read(name)
        report = readiness.assess(snapshot)
        snapshot.check_current()
    except (ValueError, OSError):
        return
    info["readiness"] = {"state": "blocked" if report["issues"] else "preliminary",
                         "issues": report["issues"], "candidates": report["candidates"],
                         "blockers": report["blockers"]}
    info["artifacts"] = {item["id"]: item.get("status", "") for item in snapshot.status["artifacts"]}


def structured_results(path, issues):
    if (path / "acceptance/testing.yaml").is_file():
        from .testing.portable import read_directory

        report = read_directory(path)
        if not report["complete"]:
            issues.append("Публикация не подтверждает выполнение плана проверок")
        return [(str(n), row["status"]) for n, row in enumerate(report["obligations"])]
    revision, _, rows = trace._structured(path / trace.RESULTS)
    if path.parent.name != "archive" and revision != readiness.revision(path):
        issues.append("Результаты относятся к другой редакции плана")
    if any(not trace.has_proof(proof) for _, _, _, proof in rows):
        issues.append("Есть проверки без подтверждения")
    return [(case, status) for _, case, status, _ in rows]


def prose(text):
    return "\n".join(line for _, line in trace.acceptance_lines(text))


def qa_counts(rows, issues):
    latest = {}
    for case, status in rows:
        case = case.strip()
        status = check.qa_status(status)
        if not case or case in latest or status not in check.STATUSES:
            issues.append(f"Проверьте ID и статус проверки «{case}»")
        if case:
            latest[case] = status
    if not latest:
        issues.append("Нет результатов проверок")
    counts = Counter(latest.values())
    return {key: counts[key] for key in ("passed", "failed", "blocked")}


def reports(path, info):
    issues = []
    acceptance = path / "acceptance.md"
    if acceptance.is_file():
        errors = []
        check.check_acceptance(acceptance, errors)
        issues.extend(item["message"] for item in errors)
    qa = next((p for p in (path / "acceptance/qa-report.md", path / "qa-report.md") if p.is_file()), None)
    results = path / "acceptance/results.json"
    if results.is_file():
        if acceptance.exists() or qa:
            issues.append("Смешаны results.json и отчёты Markdown")
        else:
            try:
                rows = structured_results(path, issues)
                info["qa"] = qa_counts(rows, issues)
            except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
                issues.append("Не удалось проверить results.json")
    elif qa:
        rows = check.normalized_rows(prose(read(qa)))
        info["qa"] = qa_counts(((row.get("id") or row.get("case") or next(iter(row.values()), ""),
                                row.get("status") or row.get("result", ""))
                               for row in rows if row.get("status") is not None
                               or "result" in row), issues)
    if acceptance.exists() or results.is_file() or issues:
        info["acceptance"] = {"issues": issues}


def change_status(name, location, use_cli, *, tree=None):
    root, path, archived = location
    if not path:
        return {"name": name, "found": False, "archived": False, "path": "", "artifacts": {}, "tasks": None}
    info = {"name": name, "found": True, "archived": archived, "path": str(path), "artifacts": {}, "tasks": None}
    if use_cli and not archived and shutil.which("openspec"):
        cli_status(root, name, info)
    if not info["artifacts"]:
        for artifact in PLANNING:
            exists = any(path.glob("specs/**/*.md")) if artifact == "specs" else (path / f"{artifact}.md").exists()
            info["artifacts"][artifact] = "done" if exists else "missing"
        if (path / "acceptance" / "qa-plan.md").exists():
            info["artifacts"]["qa-plan"] = "done"
    if tree is None:
        tree = tasks(root, path)
    if tree["items"]:
        info["tasks"] = {"total": len(tree["items"]), "complete": sum(row["done"] for row in tree["items"])}
    reports(path, info)
    return info


def planned_status(state):
    value = state.strip(" `*.").casefold()
    if value in ("принят", "принято", "принята"):
        return "accepted"
    if value in ("реализован", "реализовано", "реализована"):
        return "implemented"
    return "dropped" if DROPPED.match(value) else value


def derived_status(slice_, change):
    state = planned_status(slice_["state"])
    if change and change["archived"]:
        return "archived"
    if state == "dropped" or any(DROPPED.match(s) for s in re.findall(r"\(([^)]+)\)", slice_["heading"])):
        return "dropped"
    tasks = (change or {}).get("tasks") or {}
    if tasks.get("total") and tasks["complete"] < tasks["total"]:
        if tasks["complete"] or state in ("implemented", "accepted", "in-progress"):
            return "in-progress"
    elif state in ("implemented", "accepted"):
        qa = (change or {}).get("qa") or {}
        issues = (change or {}).get("acceptance", {}).get("issues")
        if state == "accepted" and not (issues or qa.get("failed") or qa.get("blocked")):
            return "accepted"
        return "implemented"
    elif tasks.get("total"):
        return "tasks-complete"
    if state == "in-progress":
        return state
    if change and change["found"]:
        return "specifying"
    return state if state in ("ready-for-spec", "needs-decision", "candidate") else "planned"


def question_text(text):
    """A CLI question with supporting links counts once. Resolved cards are history."""
    lines = []
    for block in re.split(r"(?m)(?=^### )", text):
        header, _, body = block.partition("\n")
        code = header.removeprefix("### ").strip()
        if not header.startswith("### ") or not check.VALID_CODE.fullmatch(code):
            lines.append(block)
            continue
        if any(check.field_name(label) == "status"
               and check.field_value(status) in ("answered", "owner decision", "closed", "resolved")
               for label, status in re.findall(r"(?m)^\*\*([^:\n]+):\*\*[ \t]*([^.,;!\n]+)", body)):
            continue
        description = next((line for line in body.splitlines() if line.startswith("**№")), "")
        lines.append(f"- {code} {description}")
    return "\n".join(lines)


def section_items(text, *, actions=None):
    """Bullets and table rows of a section as {code, text}."""
    items = []
    text = prose(text)
    for row in check.table_rows(text):
        labels = {check.field_name(k): check.field_value(v) for k, v in row.items()}
        if actions is not None and labels.get("status") in ("closed", "answered", "resolved"):
            continue
        target = actions if actions is not None and labels.get("type") in ("task", "action") else items
        values = [value for key, value in row.items() if key != "_mismatch" and value]
        if values:
            joined = " · ".join(values)
            codes = check.CODE.findall(joined)
            target.append({"code": codes[0] if codes else "", "text": joined})
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("- ", "* ")):
            body = stripped[2:].strip()
            if body.lower() in ("нет", "нет.", "none", "none.", "—") or re.match(r"\[[xX]\]", body):
                continue
            codes = check.CODE.findall(body)
            items.append({"code": codes[0] if codes else "", "text": body})
    return items


def table_section(found, name):
    body = check.find_section(found, name) or ""
    return [{key: value for key, value in row.items() if key != "_mismatch"} for row in check.table_rows(body)]


def slice_record(slice_, change, open_codes, dependents):
    status = derived_status(slice_, change)
    body = "\n".join(slice_["body"])
    tasks = change["tasks"] if change else None
    record = {
        "id": slice_["id"], "title": slice_["title"], "wave": slice_["wave"] or "—", "status": status,
        "stage": STAGE[status], "planState": slice_["state"], "deps": slice_["deps"], "dependents": dependents,
        "repo": slice_["repo"], "execution": slice_["execution"], "parallel": slice_["parallel"],
        "openDecisions": sorted(open_codes & set(check.CODE.findall(body))),
        "summary": first_lines("\n".join(line for line in slice_["body"] if " | " not in line), 600),
        "tasks": {**tasks, "pct": pct(tasks["complete"], tasks["total"])} if tasks else None,
        "gates": {key: (change["artifacts"].get(name, "") if change else "") for key, name in GATES},
        "acceptance": ("issues" if change["acceptance"]["issues"] else "ok") if change and "acceptance" in change
        else "none",
        "qa": change.get("qa") if change else None,
        "readiness": (change or {}).get("readiness", {"state": "unchecked"}),
        "change": None,
    }
    if change:
        record["change"] = {"name": change["name"], "found": change["found"], "archived": change["archived"],
                            "path": change["path"],
                            "acceptanceIssues": change.get("acceptance", {}).get("issues", [])}
    return record


def package_slice(name, path):
    title = next((line[2:].strip() for line in read(path / "proposal.md").splitlines()
                  if line.startswith("# ")), name)
    return dict(id=name, title=title, wave="", state="", deps=[], change=name, repo="",
                execution="", parallel=[], body=[], heading="")


def collect(set_dir, roots, use_cli, *, packages=None, lookup=None, plans=None):
    map_path, roadmap_path = set_dir / "map.md", set_dir / "roadmap.md"
    map_text, roadmap_text = ("", "") if packages is not None else (read(map_path), read(roadmap_path))
    found = check.sections(prose(map_text))
    title = next((line[2:].strip() for line in map_text.splitlines() if line.startswith("# ")), set_dir.name)
    slices = list(check.parse_roadmap(prose(roadmap_text)).values())
    if packages is not None:
        slices = [package_slice(path.name, path) for path in packages]
    for slice_ in slices:
        if packages is not None:
            continue
        if slice_["change"] in ("—", "-"):
            slice_["change"] = ""
            continue
        if not slice_["change"]:
            for name in BACKTICK.findall(slice_["heading"] + "\n" + "\n".join(slice_["body"][:6])):
                if locate_change(name, roots)[1]:
                    slice_["change"] = name
                    break
    frontier_text = check.find_section(found, "Open frontier") or check.find_section(found, "Open questions") or ""
    actions = []
    frontier = section_items(question_text(frontier_text), actions=actions)
    open_codes = {item["code"] for item in frontier if item["code"]}
    records = []
    for index, slice_ in enumerate(slices):
        if packages is not None:
            path = packages[index]
            if path.parent.name == "archive":
                slice_["id"] = "archive/" + path.name
            slice_["state"] = (plans or {}).get(str(path), "")
            change = lookup(path)
        elif slice_["change"]:
            location = locate_change(slice_["change"], roots)
            change = lookup(location[1]) if lookup and location[1] else change_status(slice_["change"], location, use_cli)
        else:
            change = None
        dependents = [other["id"] for other in slices if slice_["id"] in other["deps"]]
        records.append(slice_record(slice_, change, open_codes, dependents))

    waves = []
    for record in (records if packages is None else []):
        wave = next((item for item in waves if item["id"] == record["wave"]), None)
        if not wave:
            wave = {"id": record["wave"], "slices": []}
            waves.append(wave)
        wave["slices"].append(record["id"])
    by_id = {record["id"]: record for record in records}
    for wave in waves:
        members = [by_id[ident] for ident in wave["slices"]]
        counts = {}
        for record in members:
            counts[record["status"]] = counts.get(record["status"], 0) + 1
        closed = sum(record["status"] in CLOSED for record in members)
        wave.update({
            "title": "Без волны" if wave["id"] == "—" else f"Волна {wave['id']}",
            "status": "done" if closed == len(members) else "active" if any(r["status"] in ACTIVE for r in members)
            else "upcoming",
            "closed": closed, "total": len(members), "progressPct": pct(closed, len(members)), "counts": counts,
        })
    waves.sort(key=lambda w: (w["id"] == "—", int(w["id"]) if w["id"].isdigit() else 10**6, w["id"]))

    issues = []
    if map_text:
        check.check_map(map_path, issues)
    if roadmap_text:
        check.check_roadmap(roadmap_path, map_path if map_text else None, issues)
    recent, event_count = [], 0
    if set_dir.parent.name == ".spydell" and (set_dir / "history").is_dir():
        from .event_store import local, records as event_records
        try:
            stored = event_records(local(set_dir.parents[2], set_dir.name))
            event_count = len(stored)
            recent = sorted(stored.values(), key=lambda e: (e["occurred_at"], e["id"]), reverse=True)[:8]
        except (ValueError, OSError):
            check.issue(issues, "history", "Проверьте журнал событий инициативы")
    decisions = section_items(check.find_section(found, "Accepted decisions") or check.find_section(found, "Decisions") or "")
    live = {record["change"]["path"]: record for record in records
            if record["status"] not in ("dropped", "archived") and record["tasks"]}.values()
    tasks_total = sum(record["tasks"]["total"] for record in live)
    tasks_complete = sum(record["tasks"]["complete"] for record in live)
    status_counts = Counter(record["status"] for record in records)
    return {
        "format": "spydell-dashboard", "version": FORMAT_VERSION,
        "generated": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "initiative": title, "set": str(set_dir),
        "summary": {
            "state": first_lines(check.find_section(found, "State") or ""),
            "next": first_lines(check.find_section(found, "Next step") or ""),
            "verdict": first_lines(check.find_section(found, "Overall verdict") or "", 300),
            "contract": first_lines(check.find_section(found, "Run contract") or "", 600),
        },
        "kpis": {
            "slices": len(records),
            "accepted": status_counts["accepted"], "implemented": status_counts["implemented"],
            "archived": status_counts["archived"], "tasksDone": status_counts["tasks-complete"],
            "wavesTotal": len(waves), "wavesDone": sum(wave["status"] == "done" for wave in waves),
            "tasksTotal": tasks_total, "tasksComplete": tasks_complete, "tasksPct": pct(tasks_complete, tasks_total),
            "frontier": len(frontier), "actions": len(actions), "decisions": len(decisions), "issues": len(issues),
        },
        "statusCounts": status_counts,
        "waves": waves,
        "slices": records,
        "frontier": frontier, "actions": actions,
        "recentDecisions": decisions[-8:],
        "events": recent, "eventCount": event_count,
        "team": table_section(found, "Team"),
        "sessions": table_section(found, "Sessions"),
        "runLog": [] if packages is not None else table_section({"log": read(set_dir / "run-log.md")}, "log")[-40:],
        "issues": issues,
        "openspec": {"roots": [str(root) for root in roots], "cli": bool(use_cli and shutil.which("openspec"))},
    }


def export(snapshot, repo, out, json_path, no_openspec):
    set_dir = snapshot.expanduser().resolve()
    if not (set_dir / "map.md").exists() and not (set_dir / "roadmap.md").exists():
        raise ValueError(f"{set_dir} has neither map.md nor roadmap.md")
    roots = find_roots(set_dir, repo)
    source = cache.source(set_dir, roots) if not out and not json_path else None
    data = collect(set_dir, roots, not no_openspec)
    out = (out or set_dir / "dashboard.html").expanduser().resolve()
    json_path = (json_path or out.with_suffix(".json")).expanduser().resolve()
    if out == json_path:
        raise ValueError("Для HTML и JSON нужны разные пути")
    payload = json.dumps(data, ensure_ascii=False, indent=1)
    out.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    body = (payload + "\n").encode()
    template = TEMPLATE.read_text(encoding="utf-8")
    if PLACEHOLDER not in template:
        raise ValueError(f"В шаблоне {TEMPLATE} нет поля данных")
    html = template.replace(PLACEHOLDER, payload.replace("</", "<\\/")).encode()
    if source and source == cache.source(set_dir, roots):
        html += cache.seal(set_dir, *source, html, body)
    json_path.write_bytes(body)
    out.write_bytes(html)
    return {"html": str(out), "json": str(json_path), "slices": len(data["slices"]), "waves": len(data["waves"])}
