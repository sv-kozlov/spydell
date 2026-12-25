"""Synchronize pinned plan inputs and the managed Cases table."""

import re
from contextlib import nullcontext
from difflib import unified_diff

import yaml

from .. import trace, transaction
from ..readiness import revision
from ..state import identifier
from ..storage import _regular
from ..workspace import checkout
from .plan import digest
from .schema import relative, require
from .store import load, local, read_yaml

from .projection import _project, check_projection


def _matrix(root, directory, source, requested):
    """Only add a Q to one explicitly identified, existing matrix row."""
    if not requested:
        require(requested == {}, "links")
        return source
    from ..resource_writer import next_qa_number
    from ..storage import _markdown_files
    from .schema import items, mapping

    mapping(requested, "links")
    entries = {}
    trace.inspect(directory, collect=entries)
    by_scenario = {}
    existing = set()
    for item, rows in entries.items():
        key = (item.path, item.requirement, item.title)
        for location, row in rows:
            by_scenario.setdefault(key, []).append((int(location.split(":")[-1]), row))
            existing.update(trace.check_ids(trace.test_name(row))[0])
    number = next_qa_number(_markdown_files(root, directory))
    raw = source.splitlines(keepends=True)
    for code in sorted(requested, key=lambda x: (len(x), x)):
        require(trace.CASE.fullmatch(code), f"links.{code}")
        if code not in existing:
            require(code == f"Q{number:02d}", f"links.{code}", f"next ID Q{number:02d}")
            number += 1
        for _, key in items(requested[code], f"links.{code}"):
            require(
                isinstance(key, list) and all(isinstance(k, str) for k in key),
                f"links.{code}",
            )
            found = by_scenario.get(tuple(key), [])
            require(len(found) == 1, f"links.{code}", "expected one scenario row")
            ((line, row),) = found
            if code in trace.check_ids(trace.test_name(row))[0]:
                continue
            column = next(
                (
                    k
                    for k in ("qa", "test", "тест", "test or qa", "тест или qa")
                    if k in row
                ),
                None,
            )
            require(column, f"links.{code}", "test column required")
            index = list(row).index(column) + 1
            cells = re.split(r"(?<!\\)\|", raw[line - 1])
            require(
                len(cells) >= len(row) + 1 and not cells[0].strip(), f"links.{code}"
            )
            value = cells[index]
            require("<!--" not in value, f"links.{code}", "comment inside target cell")
            ids = value.strip()
            if code not in trace.check_ids(ids)[0]:
                replacement = code if ids in ("", "—", "-") else ids + "; " + code
                cells[index] = (
                    value.replace(ids, replacement, 1) if ids else " " + code + " "
                )
                raw[line - 1] = "|".join(cells)
    return "".join(raw)


def _changes(root, files):
    changes, diff = [], []
    for path, old, new in files:
        if old == new.encode():
            continue
        name = path.relative_to(root).as_posix()
        changes.append((name, old, new))
        diff.extend(
            unified_diff(
                (old or b"").decode().splitlines(True),
                new.splitlines(True),
                fromfile=name if old is not None else "/dev/null",
                tofile=name,
            )
        )
    return changes, "".join(diff)


def sync(project, args, write=False):
    change = identifier(args["change"])
    root = project.planning
    directory = local(root, "openspec/changes/" + change)
    target = local(directory, "acceptance/testing.yaml")
    with transaction.writing(root) if write else nullcontext():
        initial = revision(directory)
        old = target.read_bytes() if target.exists() else None
        if old is None and any(
            local(directory, name).exists()
            for name in (trace.TECHNICAL, trace.QA, trace.RESULTS)
        ):
            raise ValueError("legacy_results_present")
        draft = args.get("path")
        require(old is not None or draft, "path", "plan draft required")
        if draft:
            relative(draft, "path")
        source = _regular(project.root, draft) if draft else target
        plan = read_yaml(source, "spydell.plan/v2")
        draft_hash = digest(source.read_bytes().decode()) if draft else None
        current = None
        plan.setdefault("pins", {"catalog_slice": "pending", "cases": {}})
        cases = local(directory, "acceptance/qa-plan.md")
        original = cases.read_bytes()
        if old is not None:
            current = read_yaml(target, "spydell.plan/v2") if draft else plan
            check_projection(original.decode(), current)
        matrix = local(directory, "acceptance/spec-matrix.md")
        raw_matrix = matrix.read_bytes()
        requested = plan.pop("links", {}) if draft else {}
        matrix_text = _matrix(root, directory, raw_matrix.decode(), requested)
        state = load(
            project, change, preview=True, proposed=plan, matrix_text=matrix_text
        )
        updated, stamp = _project(project, cases, original.decode(), state)
        index = trace.Trace(directory, matrix_text=matrix_text, qa_text=updated)
        errors = trace.inspect(directory, index=index)
        if errors:
            raise ValueError(str(errors))
        proposed = dict(plan, pins=state["pins"], projection_digest=stamp)
        text = (
            old.decode()
            if proposed == current
            else yaml.safe_dump(proposed, allow_unicode=True, sort_keys=False)
        )
        changes, diff = _changes(
            root,
            [
                (target, old, text),
                (cases, original, updated),
                (matrix, raw_matrix, matrix_text),
            ],
        )
        scope = [
            str(project.root),
            str(root),
            project.store,
            checkout(root, revision=True),
        ]
        token = digest(
            [
                scope,
                change,
                state["revision"],
                draft,
                draft_hash,
                proposed,
                updated,
                matrix_text,
            ]
        )[7:]
        require(initial == state["revision"] == revision(directory), "plan_changed")
        if write or args.get("revision") is not None:
            require(args.get("revision") == token, "revision_mismatch")
        if write:
            transaction.commit(root, changes)
        return {
            "operation": "sync",
            "change": change,
            "mode": "v2",
            "revision": token,
            "package_revision": revision(directory),
            "written": write,
            "complete": True,
            "changed": [name for name, _, _ in changes],
            "diff": diff,
        }
