"""Git documents in, derived facts out. Never check out a ref or execute its code."""

from collections import defaultdict
import hashlib
from pathlib import Path
import re
import tempfile

from . import knowledge, links, origins, trace, event_store, event_git
from .document_paths import allowed, safe
from .state import Project, _git, identifier
from .git_documents import tree, common, resolve
from .transaction import pending
from . import task_metadata

LIMIT = 64_000_000


def _selected(path, change):
    if not all(allowed(part) for part in Path(path).parts):
        return False
    if re.fullmatch(r"docs/\.spydell/[^/]+/map\.md", path):
        return True
    match = re.fullmatch(r"openspec/changes/([^/]+)/.+\.md", path)
    return bool(match and match[1] != "archive" and (change is None or match[1] == change))


def _base(root, revision, change):
    return tree(root, revision, lambda p: _selected(p, change), "openspec/changes", "docs/.spydell")


def _working(root, change):
    pending(root / "docs/.spydell")
    files = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                 "--", "openspec/changes", "docs/.spydell")
    documents = {}
    remaining = LIMIT
    for path in sorted(set(files.split("\0"))):
        if not _selected(path, change):
            continue
        source = root / path
        if not source.exists() and not source.is_symlink():
            continue
        if not safe(root, path):
            raise ValueError(f"Недоступный документ {path}")
        remaining -= source.stat().st_size
        if remaining < 0:
            raise ValueError("Слишком большой снимок рабочей копии")
        documents[path] = source.read_bytes().decode()
    return documents


def _hash(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _load(documents, names):
    # The existing trace reader needs paths. Materialize only inert, bounded Markdown.
    with tempfile.TemporaryDirectory(prefix="spydell-knowledge-") as tmp:
        project = Project(Path(tmp))
        for name, text in documents.items():
            dest = project.planning / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        return {name: _package(project, name, documents) for name in sorted(names)}


def _package(project, name, documents):
    prefix = f"openspec/changes/{name}/"
    directory = project.planning / prefix
    index = trace.Trace(directory)
    dependencies = {}
    task_issues = []
    task_file = directory / "tasks.md"
    if task_file.is_file():
        for number, line in trace._lines(task_file):
            if match := links.TASK.match(line):
                task = match[1]
                desc, errors = task_metadata.graph_description(line)
                fields = task_metadata.dependencies(desc)
                if (task in dependencies or errors or len(fields) > 1 or fields and fields[0][2] is None):
                    task_issues.append(f"tasks.md:{number} — проверьте номер и зависимости {task}")
                dependencies[task] = fields[0][2] if fields else []
    rows, issues = knowledge.matrix(directory, dependencies if task_file.is_file() else None, index=index)
    issues.extend(task_issues)
    origins.requirement_origins(project, index, rows)
    origins.resolve(project, index, rows)
    edges = set()
    for path, text in documents.items():
        if not path.startswith(prefix):
            continue
        for ref in links.occurrences(text):
            if ref.relation == "reference" or re.match(r"^\w+:", ref.target):
                continue
            target, sep, anchor = ref.target.partition("#")
            address = links.target(path, target)
            if Path(address).is_absolute() or ".." in Path(address).parts:
                issues.append(f"{path}:{ref.line} — ссылка вне проекта")
                continue
            edges.add((path, ref.relation, address + sep + anchor))
    # Keep one semantic fingerprint per scenario. Ignore line shifts and display names of stable IDs.
    sections = {}
    for path, headings in index.headings.items():
        lines = documents[prefix+path].splitlines()
        requirement = ""
        for pos, end in zip(headings, [*list(headings)[1:], len(lines)+1]):
            heading = headings[pos]
            body = "\n".join(lines[pos:end-1]).strip()
            if heading.startswith("### Requirement:"):
                requirement = body
            elif heading.startswith("#### Scenario:"):
                sections[f"{path}:{pos}"] = _hash(requirement + "\0" + body)
    for row in rows:
        row["criteria"] = sections.get(row["spec"])
        for ref in row.get("origin_refs", []):
            if ref["resolution"] != "resolved":
                issues.append(f'{row["source"]} — {ref["resolution"]} {ref.get("id", row.get("origin", ""))}')
    relations = [dict(source=a, relation=b, target=c) for a, b, c in sorted(edges)]
    return dict(change=name, rows=rows, relations=relations, issues=sorted(set(issues)),
                impact=origins.impact(rows, dependencies), origins_digest=knowledge.digest(rows))


def _signatures(rows):
    groups = defaultdict(list)
    for row in rows:
        key = (row["path"], row["requirement"], row.get("scenario_id", row["scenario"]))
        groups[key].append((row["criteria"], sorted(row["tasks"]), sorted(row["checks"]),
                            sorted(row["qa_cases"]), knowledge.digest([row]), row["implementation"]))
    return {k: sorted(v) for k, v in groups.items()}


def _delta(left, right, paths):
    a, b = left["rows"], right["rows"]
    old, new = _signatures(a), _signatures(b)
    keys = [k for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)]
    refs = origins.snapshot(a)
    current = origins.snapshot(b)
    removed, added = origins.changes(refs-current), origins.changes(current-refs)
    affected = set(keys)
    # A change in execution instructions or verification plans may affect any row.
    if any(not p.startswith("specs/") and p != "acceptance/spec-matrix.md" for p in paths):
        affected.update(old.keys() | new.keys())
    rows = [r for r in a+b if (r["path"], r["requirement"], r.get("scenario_id", r["scenario"])) in affected]
    changed = {(r.get("map", ""), r["id"]) for r in removed + added if "id" in r}
    parents = {**left["impact"]["depends_on"], **right["impact"]["depends_on"]}
    return dict(change=right["change"], files=paths,
                decisions=[dict(map=m, id=d) for m, d in sorted(changed)],
                requirements=sorted({r["requirement"] for r in rows}),
                scenarios=[dict(path=k[0], requirement=k[1], scenario=k[2],
                                status="added" if k not in old else "removed" if k not in new else "changed")
                           for k in keys],
                origins_removed=removed, origins_added=added, impact=origins.impact(rows, parents),
                relations_added=[r for r in right["relations"] if r not in left["relations"]],
                relations_removed=[r for r in left["relations"] if r not in right["relations"]],
                new_issues=sorted(set(right["issues"])-set(left["issues"])), issues=right["issues"])


def compare(root, base="HEAD", change=None):
    if change:
        identifier(change)
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_/.\-~^]*", base):
        raise ValueError("Укажите ветку или коммит Git")
    head = _git(root, "rev-parse", "--verify", "HEAD").strip()
    revision = common(root, head, resolve(root, base))
    old_events = event_store.read_tree(root, revision)
    current_events = event_store.local(root)
    journal = event_git.delta(old_events, current_events, change)
    before = _base(root, revision, change)
    after = _working(root, change)
    files = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    names = {identifier(k.split("/")[2]) for k in before.keys() | after.keys() if k.startswith("openspec/")}
    if change and change not in names:
        raise ValueError("Пакет не найден")
    if not any(k.startswith("docs/") for k in files):
        names = {k.split("/")[2] for k in files}
    left, right = _load(before, names), _load(after, names)
    changes = []
    for name in sorted(names):
        prefix = f"openspec/changes/{name}/"
        paths = [k[len(prefix):] for k in files if k.startswith(prefix)]
        delta = _delta(left[name], right[name], paths)
        if paths or delta["scenarios"] or delta["new_issues"]:
            changes.append(delta)
    if (after != _working(root, change) or current_events != event_store.local(root)
            or head != _git(root, "rev-parse", "--verify", "HEAD").strip()):
        raise ValueError("Рабочая копия изменилась во время сравнения")
    return dict(base=revision, head=head, files=files, changes=changes, history=journal, authorized=False,
                scope="Planning documents and journal. Check affected tests and evidence before acceptance.")


def report(root, change):
    identifier(change)
    documents = _working(root, change)
    if not any(k.startswith("openspec/") for k in documents):
        raise ValueError("Пакет не найден")
    result = _load(documents, [change])[change]
    if documents != _working(root, change):
        raise ValueError("Рабочая копия изменилась во время чтения")
    return dict(result, authorized=False, scope="Document links only. No execution or acceptance.")


def markdown(result):
    lines = ["# Spydell", "", result["scope"]]
    if "base" in result:
        lines += ["- " + e["status"] + " " + e["id"] for e in result["history"]["events"]]
        lines += ["- " + issue["code"] for issue in result["history"]["issues"]]
        lines.extend(["", f'Git {result["base"]} → {result["head"]} + working tree',
                      *["- " + p for p in result["files"]]])
    for item in result.get("changes", [result]):
        lines += ["", "## " + item["change"]]
        for field in ("implemented_by", "checked_by", "qa_cases"):
            lines.append(f'- {field} — {", ".join(item["impact"][field]) or "—"}')
        for d in item.get("decisions", []):
            lines.append(f'- {d["map"]}#{d["id"]}')
        for row in item.get("rows", item.get("scenarios", [])):
            lines.append(f'- {row["requirement"]} → {row["scenario"]} → '
                         + row.get("status", ", ".join(row.get("checks", []))))
        for edge in item.get("relations", []):
            lines.append(f'- {edge["source"]} → {edge["relation"]} → {edge["target"]}')
        lines.extend("- " + issue for issue in item["issues"])
    return "\n".join(lines)
