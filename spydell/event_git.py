"""Read-only, ref-scoped Git navigation and three-way conflict checks."""

from pathlib import Path
import re
import tempfile

from . import events, identities
from .git_documents import common, resolve, tree
from .state import _git
from .event_store import BASE, read_tree, records


def mutations(before, after, side):
    return [dict(code="removed_event" if name not in after else "modified_event", path=name,
                 side=side, hint="Keep the published file and add a rollback or correction event.")
            for name in sorted(before) if before[name] != after.get(name)]


def _trailers(root, sha):
    body = _git(root, "log", "--format=%H%x00%(trailers:key=Spydell,valueonly,separator=%x1e)%x00", sha)
    parts = body.split("\0")
    for commit, values in zip(parts[::2], parts[1::2]):
        for key in values.split("\x1e"):
            if re.fullmatch(events.UUID, key.strip()):
                yield key.strip(), commit.strip()


def _recorded(root, sha):
    body = _git(root, "log", "--format=%x00%H", "--name-only", "--diff-filter=A", "--relative", sha, "--", BASE)
    for block in body.split("\0")[1:]:
        commit, *names = block.splitlines()
        for name in names:
            if match := events.PATH.fullmatch(name):
                yield match[2], commit


def navigation(sources, selected, all_records, *, planning_sha):
    hits, issues = [], []
    for alias, (root, ref) in sources.items():
        scope = dict(repo=alias, ref=ref)
        try:
            sha = planning_sha if alias == "planning" and planning_sha else resolve(root, ref)
            if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
                issues.append(dict(scope, code="shallow"))
            for key, commit in _trailers(root, sha):
                if key not in all_records:
                    issues.append(dict(scope, id=key, sha=commit, code="orphan_trailer"))
                elif key in selected:
                    hits.append(dict(scope, id=key, sha=commit, reason="Spydell trailer", kind="explicit"))
            if alias == "planning" and selected:
                for key, commit in _recorded(root, sha):
                    if key in selected:
                        hits.append(dict(scope, id=key, sha=commit, reason="Event file added", kind="recorded"))
        except (OSError, ValueError):
            issues.append(dict(scope, code="git_unavailable"))
    explicit = {h["id"] for h in hits if h["kind"] == "explicit"}
    for key in sorted(selected.keys() - explicit):
        hits.append(dict(id=key, kind="unresolved", reason="No explicit implementation commit"))
    return dict(hits=hits, issues=issues, complete=not issues and len(explicit) == len(selected))


def _objects(root, sha, side, errors):
    def selected(name):
        return (name.endswith(".md") and not name.startswith("openspec/changes/archive/")
                and all(part not in ("", ".", "..", ".git") for part in Path(name).parts))

    files = tree(root, sha, selected, "openspec/changes", BASE)
    with tempfile.TemporaryDirectory(prefix="spydell-identities-") as tmp:
        folder = Path(tmp).resolve()
        for name, text in files.items():
            dest = folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        rows, issues = identities.scan(folder)
    errors.extend(dict(code="identity_issue", side=side, message=msg) for msg in issues)
    return {(r["namespace"], r["id"]): r["creation"] for r in rows}


def merge(root, left, right):
    a, b = resolve(root, left), resolve(root, right)
    if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        return dict(complete=False, issues=[dict(code="shallow")])
    try:
        base = common(root, a, b)
    except ValueError:
        return dict(complete=False, issues=[dict(code="uncertain_base")])
    old, first, second = [read_tree(root, sha) for sha in (base, a, b)]
    issues = mutations(old, first, "left") + mutations(old, second, "right")
    baseline = records(old)
    left_rows, right_rows = records(first), records(second)
    for key in sorted(left_rows.keys() & right_rows.keys()):
        if left_rows[key] != right_rows[key]:
            issues.append(dict(code="id_collision", id=key))
    combined = {**left_rows, **right_rows}
    issues.extend(events.issues(combined))
    one = _objects(root, a, "left", issues)
    two = _objects(root, b, "right", issues)
    for namespace, code in sorted(one.keys() & two.keys()):
        if one[namespace, code] != two[namespace, code]:
            issues.append(dict(code="object_collision", namespace=namespace, id=code))
    return dict(base=base, left=a, right=b, issues=issues, complete=not issues,
                added_left=sorted(left_rows.keys() - baseline.keys()),
                added_right=sorted(right_rows.keys() - baseline.keys()),
                scope="Event records and generated resource markers only. No merge authorization.")


def delta(before, after, change=None):
    old, new = records(before), records(after)
    items = []
    for key in sorted(old.keys() | new.keys()):
        if old.get(key) == new.get(key):
            continue
        if change and not any(r.get("change") == change for group in (old, new)
                              for r in group.get(key, {}).get("refs", [])):
            continue
        items.append(dict(id=key, status="added" if key not in old else "removed" if key not in new else "changed"))
    return dict(events=items, issues=mutations(before, after, "working") + events.issues(new))
