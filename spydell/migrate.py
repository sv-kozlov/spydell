"""Preview and atomically migrate the structural labels of active planning files."""

from collections import defaultdict
from contextlib import nullcontext
from difflib import unified_diff
from pathlib import Path

from . import graph, migrate_maps, migrate_tasks, task_files, trace, transaction
from .state import StateError, _BOX, identifier, task_paragraph
from .storage import _regular


_HISTORY = {"archive", "archives", "report", "reports", "acceptance", "fixtures", "tests"}


def _folders(folder, selected=None):
    if folder.resolve() != folder:
        raise StateError(f"Linked directory: {folder}")
    if not folder.exists() and not selected:
        return
    candidates = [folder / selected] if selected else sorted(folder.iterdir())
    for item in candidates:
        if item.name.startswith(".") or item.name.casefold() in _HISTORY:
            if selected:
                raise StateError(f"Not an active directory: {selected}")
            continue
        if item.is_symlink() or (selected and not item.is_dir()):
            raise StateError(f"Unavailable directory: {item}")
        if item.is_dir():
            yield item


def _files(root, change, initiative):
    """Use tracked task paths. Never recurse into arbitrary documents or history."""
    if not initiative:
        for directory in _folders(root / "openspec/changes", change):
            for path in task_files.files(root, directory.name):
                if not any(part.startswith(".") or part.casefold() in _HISTORY for part in path.relative_to(directory).parts[:-1]):
                    yield path
    if not change:
        if not initiative:
            for path in (root / "openspec/priorities.md", root / "docs/product-map.md"):
                if path.exists() or path.is_symlink():
                    yield path
        for directory in _folders(root / "docs/.spydell", initiative):
            for name in ("map.md", "roadmap.md"):
                path = directory / name
                if path.exists() or path.is_symlink():
                    yield path


def _graph(documents):
    tasks = []
    for name, text in documents:
        lines = text.splitlines()
        for number, line in trace.acceptance_lines(text):
            if _BOX.match(line):
                done, description, _ = task_paragraph(lines, number)
                tasks.append(dict(sourcePath=name, line=number, done=done, description=description))
    report = graph.analyze(tasks)
    if report["issues"]:
        raise StateError("; ".join(report["issues"]))
    return report


def migrate(project, *, apply=False, change=None, initiative=None):
    if project.store:
        raise StateError("Migration operates on local planning files. Omit --store.")
    if change is not None:
        identifier(change)
    if initiative is not None and (not initiative.strip() or Path(initiative).name != initiative
                                   or initiative.startswith(".") or change is not None):
        raise StateError("Expected one initiative directory name")
    root = project.planning
    changes, plans = [], defaultdict(list)
    with transaction.writing(root) if apply else nullcontext():
        scanned = 0
        for path in _files(root, change, initiative):
            name = path.relative_to(root).as_posix()
            raw = _regular(root, name).read_bytes()
            text = raw.decode("utf-8")
            scanned += 1
            module = migrate_tasks if path.name in ("tasks.md", "priorities.md") else migrate_maps
            try:
                result = module.translate(name, text)
                if result != text:
                    if module.translate(name, result) != result:
                        raise StateError("Migration would require a second pass")
                    changes.append((name, raw, result))
            except ValueError as exc:
                raise StateError(f"{name}: {exc}") from exc
            if path.name == "tasks.md":
                plans[Path(name).parts[2]].append((name, text, result))
        # Include unchanged siblings: a dependency may cross tracked task files.
        for package, files in plans.items():
            if any(old != new for _, old, new in files):
                before = _graph([(name, old) for name, old, _ in files])
                if before != _graph([(name, new) for name, _, new in files]):
                    raise StateError(f"{package}: task graph or completion marks would change")
        if apply and changes:
            transaction.commit(root, changes)
    report = {"applied": apply, "scanned": scanned, "files": [name for name, _, _ in changes],
              "line_shifts": [name for name, old, new in changes if old.count(b"\n") != new.count("\n")],
              "recheck": [name for name, items in plans.items() if any(a != b for _, a, b in items)]}
    if not apply:
        report["diff"] = "\n".join(
            line for name, raw, result in changes
            for line in unified_diff(raw.decode().splitlines(), result.splitlines(),
                                     "a/" + name, "b/" + name, lineterm="")
        )
    return report
