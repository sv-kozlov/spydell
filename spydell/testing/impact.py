"""Read-only change inventory for both legacy projects and pinned test plans."""

import os
import subprocess
from collections import defaultdict, deque
from fnmatch import fnmatchcase

from .. import trace
from .schema import validate_card, validate_catalog
from .store import local, read_yaml


def _changes(root, base):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")

    def git(*args, allowed=(0,)):
        try:
            proc = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "-c",
                    "core.fsmonitor=false",
                    *args,
                ],
                check=False,
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("git_unavailable") from exc
        if proc.returncode not in allowed:
            raise ValueError("git_inventory_failed: " + args[0])
        return proc.stdout.decode("utf-8")

    def commit(ref):
        return git(
            "rev-parse",
            "--verify",
            "--quiet",
            "--end-of-options",
            ref + "^{commit}",
            allowed=(0, 1),
        ).strip()

    if base is not None and (not base or "\0" in base):
        raise ValueError("invalid_base")
    head = commit("HEAD")
    start = head if base is None else commit(base)
    if base is not None and (not start or not head):
        raise ValueError("invalid_base")
    # Keep layers separate. A working-tree edit can undo a staged change.
    diff = (
        "diff",
        "--relative",
        "--name-only",
        "-z",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
    )
    paths = set(
        git("ls-files", "--others", "--exclude-standard", "-z", "--", ".").split("\0")
    )
    # A reservation or publication creates this lock even before project init.
    # Only skip the untracked lock. Always report staged or tracked changes.
    paths.discard("docs/.spydell/.resources.lock")
    for layer in (("--cached",), ()):
        paths.update(git(*diff, *layer, "--", ".").split("\0"))
    if start != head:
        paths.update(git(*diff, start, head, "--", ".").split("\0"))
    return start or None, sorted(paths - {""})


def _matches(path, pattern):
    """Match whole path segments. Only '*' and standalone '**' have special meaning."""
    parts = path.split("/")
    positions = {0}
    for segment in pattern.split("/"):
        if not positions:
            return False
        if segment == "**":
            positions = range(min(positions), len(parts) + 1)
        else:
            literal = segment.replace("[", "[[]").replace("?", "[?]")
            positions = {
                i + 1
                for i in positions
                if i < len(parts) and fnmatchcase(parts[i], literal)
            }
    return len(parts) in positions


def _reach(catalog, paths, gaps):
    components = catalog["components"]
    consumers = defaultdict(list)
    names = sorted(components)
    for name in names:
        for dependency in components[name].get("depends_on", []):
            consumers[dependency].append(name)
    reached = {}
    for path in paths:
        matched = False
        for key in names:
            if any(_matches(path, p) for p in components[key]["paths"]):
                matched = True
                reached.setdefault(key, [path, key])
        if not matched:
            gaps.append({"code": "unmapped", "path": path})

    # Seed *all* directly changed components before stepping one edge outwards.
    queue = deque(reached)
    while queue:
        key = queue.popleft()
        status = components[key].get("consumers", "unknown")
        if status != "complete":
            gaps.append({"code": status, "component": key})
        for child in consumers[key]:
            if child not in reached:
                reached[child] = reached[key] + [child]
                queue.append(child)

    # A branch ending in a cycle can have complete edges but lead to no rule.
    covered = {
        c
        for rule in catalog["rules"].values()
        for c in rule["components"]
        if c in reached
    }
    pending = list(covered)
    while pending:
        for dep in components[pending.pop()].get("depends_on", []):
            if dep in reached and dep not in covered:
                covered.add(dep)
                pending.append(dep)
    for name in sorted(reached.keys() - covered):
        gaps.append({"code": "unmapped_component", "component": name})
    return reached


def _legacy_catalog(path, gaps):
    if not path.exists():
        gaps.append({"code": "missing_catalog", "path": "qa/testing.yaml"})
        return {"components": {}, "rules": {}}
    catalog = read_yaml(path, "spydell.catalog/v1")
    validate_catalog(catalog, str(path), inventory=True)
    links = {c for rule in catalog["rules"].values() for c in rule["components"]}
    for component in catalog["components"].values():
        links.update(component.get("depends_on", []))
    for name in sorted(links - catalog["components"].keys()):
        gaps.append({"code": "unknown_component", "component": name})
    return catalog


def _legacy_checks(project, change, gaps):
    directory = local(project.planning, "openspec/changes/" + change)
    matrix = trace.Trace(directory)
    name = "acceptance/spec-matrix.md"
    if not local(directory, name).is_file():
        gaps.append({"code": "missing_matrix", "path": name})
        return set()
    checks, issues = set(), []
    for _, row in matrix.rows(issues):
        ids, notes = matrix.checks(trace.test_name(row))
        checks.update(ids)
        if notes or not ids:
            gaps.append({"code": "ambiguous_check", "path": name})
    if issues:
        gaps.append({"code": "invalid_matrix", "path": name})
    return checks


def _has_card(key, catalog, directory, cards):
    for name in catalog["rules"][key].get("cards", []):
        try:
            card = cards.get(name)
            if not card:
                path = local(directory, "cases/" + name + ".yaml")
                if not path.is_file():
                    continue
                card = read_yaml(path, "spydell.case/v1")
                validate_card(name, card, str(path), catalog)
            if card["source"] == key:
                return True
        except (OSError, ValueError):
            continue
    return False


def inventory(project, state, args):
    base, paths = _changes(project.root, args.get("base"))
    gaps = []
    path = local(project.root, state.get("plan", {}).get("catalog", "qa/testing.yaml"))
    if state["mode"] == "legacy":
        catalog = _legacy_catalog(path, gaps)
        matrix = _legacy_checks(project, state["change"], gaps)
    else:
        catalog = state["catalog"]
        matrix = set(state["plan"]["checks"])

    reached = _reach(catalog, paths, gaps)
    checks, affected = {}, {}
    required_cards, debt = [], []
    for key, rule in sorted(catalog["rules"].items()):
        checks[key] = set(rule.get("checks", []))
        chains = [reached[c] for c in rule["components"] if c in reached]
        if chains:
            affected[key] = min(chains, key=lambda chain: (len(chain), chain))
        if "user_path" in rule["surfaces"] and not _has_card(
            key, catalog, path.parent, state.get("cards", {})
        ):
            (required_cards if chains else debt).append(key)
    for row in state.get("obligations", []):
        checks[row["rule"]].add(row["check_id"])
    known = {check for ids in checks.values() for check in ids}
    for check in sorted(matrix - known):
        gaps.append({"code": "unmapped_check", "check": check})
    fallback = catalog.get("fallback") if gaps else None
    if gaps and not fallback:
        gaps.append({"code": "missing_fallback"})
    directory = project.planning / "openspec/changes" / state["change"]
    reports = [
        p
        for p in (trace.TECHNICAL, trace.QA, trace.RESULTS)
        if local(directory, p).exists()
    ]
    migration = None
    if state["mode"] == "legacy":
        migration = dict(
            mode="separate_change" if reports else "map_cases",
            rules=sorted(affected),
            reports=reports,
            reference=f"openspec/changes/{state['change']}@{state['revision']}",
        )
    return {
        "migration": migration,
        "mode": state["mode"],
        "change": state["change"],
        "revision": state["revision"],
        "source": "local",
        "base": base,
        "paths": paths,
        "components": reached,
        "affected": affected,
        "checks": {k: sorted(v) for k, v in checks.items()},
        "matrix_checks": sorted(matrix),
        "required_cards": required_cards,
        "debt": debt,
        "gaps": gaps,
        "fallback": fallback,
    }
