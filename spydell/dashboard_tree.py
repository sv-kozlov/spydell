"""Read the documented project hierarchy without granting permission to run tasks."""

import re
from functools import cache
from pathlib import Path

from . import discovery, dashboard_data as data
from .dashboard_tasks import tasks


def tree_key(path):
    return "archive/" + path.name if path.parent.name == "archive" else path.name


def fill_totals(entry, keys, trees):
    entry["packages"] = keys
    items = [(key, row) for key in keys for row in trees[key]["items"]]
    totals = progress([row for _, row in items])

    def groups(depth):
        return len({(key, tuple(node["id"] for node in row["path"][:depth]))
                    for key, row in items if len(row["path"]) >= depth})

    entry["kpis"].update(tasksTotal=totals["total"], tasksComplete=totals["complete"], tasksPct=totals["pct"],
                         epics=groups(2), taskGroups=groups(3), packages=len(keys))


def build(root, folders, packages, docs):
    product = data.read(root / "docs/product-map.md")
    title = next((s[2:] for s in product.splitlines() if s.startswith("# ")), root.name)
    declaration = discovery.project_goal(root)
    goal = declaration.get("text", "Цели в документах расходятся" if declaration["status"] == "conflict" else "")
    trees, states = {}, {}

    @cache
    def lookup(path):
        archived = path.parent.name == "archive"
        name = path.name[11:] if archived else path.name
        tree = tasks(root, path)
        info = data.change_status(name, (root, path, archived), False, tree=tree)
        prefix = path.relative_to(root).as_posix() + "/"
        tree["documents"] = [s for s in docs if s.startswith(prefix)]
        trees[tree_key(path)] = tree
        return info

    initiatives = []
    owners, proposals = {}, {}
    for folder in folders:
        entry = data.collect(folder, [root], False, lookup=lookup)
        prefix = folder.relative_to(root).as_posix() + "/"
        entry.update(key=folder.name, documents=[s for s in docs if s.startswith(prefix)])
        initiatives.append(entry)
        for _, line in discovery._lines(folder / "map.md"):
            for name in re.findall(r"openspec/changes/([\w.-]+)/proposal\.md\b", line):
                proposals.setdefault(name, set()).add(folder.name)
        for record in entry["slices"]:
            change = record["change"]
            if change and change["found"]:
                key = tree_key(Path(change["path"]))
                owners.setdefault(key, set()).add(folder.name)
                state = "dropped" if record["status"] == "dropped" else data.planned_status(record["planState"])
                states.setdefault(change["path"], set()).add(state)

    # A shared package can only inherit a milestone agreed by all its slices.
    plans = {}
    for path, values in states.items():
        if len(values) == 1:
            plans[path] = next(iter(values))
        elif values <= {"accepted", "implemented"}:
            plans[path] = "implemented"
    overview = data.collect(root, [root], False, packages=packages, lookup=lookup, plans=plans)
    overview.update(initiative=title, goal=goal, key="", documents=docs)
    for field in ("frontier", "actions", "issues"):
        overview[field] = [row for entry in initiatives for row in entry[field]]
        overview["kpis"][field] = len(overview[field])
    overview["kpis"]["decisions"] = sum(i["kpis"]["decisions"] for i in initiatives)
    overview["kpis"]["initiatives"] = len(initiatives)
    active = []
    for record in overview["slices"]:
        name = record["id"]
        path = Path(record["change"]["path"])
        tree = trees[name]
        if record["status"] not in ("archived", "dropped"):
            active.append(name)
        if name not in owners:
            refs = set(re.findall(r"docs/\.spydell/([^/\s]+)/map\.md\b",
                                  data.read(path / "proposal.md") + "\n" + data.read(path / "tasks.md")))
            matches = {i["key"] for i in initiatives if i["key"] in refs}
            matches.update(proposals.get(name, ()))
            if len(matches) == 1:
                owners[name] = matches
        tree["owners"] = sorted(owners.get(name, []))
        tree["status"] = record["status"]

    fill_totals(overview, active, trees)
    for entry in initiatives:
        excluded = {r["change"]["name"] for r in entry["slices"] if r["change"] and r["status"] == "dropped"}
        excluded.difference_update(r["change"]["name"] for r in entry["slices"]
                                   if r["change"] and r["status"] != "dropped")
        keys = [k for k in active if entry["key"] in trees[k]["owners"] and k not in excluded]
        fill_totals(entry, keys, trees)
    return dict(project=overview, initiatives=initiatives, trees=trees, documents=docs)


def progress(items):
    complete = sum(row["done"] for row in items)
    return dict(total=len(items), complete=complete, pct=data.pct(complete, len(items)))
