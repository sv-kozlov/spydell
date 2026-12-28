"""Read published acceptance offline, without opening local history."""

import re

from .. import trace
from ..formats import decode_json
from ..state import Project, identifier
from .evidence import summarize
from .history import validate_run
from .plan import compile_plan, digest
from .projection import check_projection
from .publication import snapshot
from .schema import fields, items, mapping, refs, require, text, validate
from .selection import select
from .store import load, local, read_yaml, scenario_inputs


def read(project, change, *, build=None):
    """Reconcile a publication with its full plan before any report filtering."""
    root = local(project.planning, "openspec/changes")
    if change.startswith("archive/"):
        return read_directory(
            local(root, "archive/" + identifier(change[8:])), build=build
        )
    directory = local(root, identifier(change))
    if not directory.exists():
        archive = local(root, "archive")
        matches = list(archive.glob("????-??-??-" + change))
        require(len(matches) == 1, "unknown_or_ambiguous_change")
        return read_directory(matches[0], build=build)
    return read_directory(directory, build=build, project=project)


def read_directory(directory, *, build=None, project=None):
    """Read an OpenSpec change or its dated archive. Invalid sources raise ValueError."""
    require(directory.is_dir() and directory.resolve() == directory, "invalid_path")
    require(
        not any(local(directory, f).exists() for f in (trace.QA, trace.TECHNICAL)),
        "mixed_results",
    )
    try:
        packet = decode_json(local(directory, trace.RESULTS).read_text())
        return _replay(directory, packet, build, project)
    except (TypeError, KeyError, AttributeError, IndexError, RecursionError) as exc:
        raise ValueError(f"{trace.RESULTS}: invalid field {exc}") from exc


def _replay(directory, packet, build, project):
    cards = _validate(packet)
    plan = packet["plan"]
    frozen = {
        "mode": "v2",
        "project": packet["project"],
        "change": packet["change"],
        "revision": packet["revision"],
        "plan": plan,
        "pins": plan["pins"],
        "catalog": plan["catalog_slice"],
        "catalog_slice": plan["catalog_slice"],
        "cards": cards,
        "obligations": plan["obligations"],
    }
    archived = directory.parent.name == "archive"
    problem = None
    if archived:
        name = re.fullmatch(r"\d{4}-\d{2}-\d{2}-(.+)", directory.name)
        require(name and identifier(name[1]) == packet["change"], "archive_change")
        try:
            state = _archive(directory, frozen)
        except (OSError, ValueError):
            state = frozen
            problem = "unverifiable_plan"
    else:
        state = load(project or Project(directory.parents[2]), directory.name)
        require(packet["change"] == state["change"], "publication_conflict")
    require(packet["project"] == state["catalog"]["project"], "publication_conflict")
    tracked = plan["tracked_tasks"] if archived else None
    if (
        (
            problem is None
            and digest(plan) != digest(snapshot(state, directory, tracked=tracked))
        )
        or packet["revision"] != state["revision"]
        or state["pins"]["cases"]
        != {key: digest(value) for key, value in cards.items()}
        or state["pins"]["catalog_slice"] != digest(plan["catalog_slice"])
    ):
        problem = "plan_mismatch"

    selection = packet["selection"]
    summary = summarize(frozen, packet["runs"], packet["build"], selection)
    from .opinions import check_notes

    check_notes(packet, summary)
    gaps = select(project, frozen, {})["gaps"]
    historical = summary["complete"] and not gaps
    if problem == "plan_mismatch" or build and build != packet["build"]:
        keys = {_key(row) for row in state["obligations"]}
        selected = [choice for choice in selection if _key(choice) in keys]
        summary = summarize(state, packet["runs"], build or packet["build"], selected)
        problem = problem or "wrong_build"
        gaps = select(project, state, {})["gaps"]
    summary["gaps"] = gaps
    if gaps:
        summary["complete"] = False
    if problem:
        summary.update(reason=problem, complete=False)
    missing = sorted(
        {
            item["proof"]
            for run in packet["runs"]
            for attempt in run["doc"]["attempts"]
            for item in (attempt, *attempt.get("steps", []))
            if item.get("proof")
        }
    )
    return dict(
        summary,
        source="published",
        archived=archived,
        delivery_ids=packet.get("delivery_ids", []),
        historical_complete=historical,
        unavailable_artifacts=missing,
        recheck_required=bool(missing) or not summary["complete"],
        recheck_complete=not missing and summary["complete"],
        **{
            k: packet[k]
            for k in (
                "project",
                "change",
                "revision",
                "build",
                "versions",
                "cases",
                "selection",
                "findings",
                "decisions",
            )
        },
    )


def _key(row):
    return row["check_id"], row["environment"], row["stage"]


def _archive(directory, frozen):
    source = read_yaml(local(directory, "acceptance/testing.yaml"), "spydell.plan/v2")
    if "projection_digest" in source:
        qa = local(directory, "acceptance/qa-plan.md")
        check_projection(qa.read_bytes().decode() if qa.is_file() else "", source)
    scenarios, bodies = scenario_inputs(directory)
    catalog = frozen["catalog"]
    rows = compile_plan(
        source, catalog, frozen["cards"], scenarios, bodies, catalog.get("assets", {})
    )
    return dict(frozen, plan=source, pins=source["pins"], obligations=rows)


def _validate(packet):
    scope = "project change revision build"
    fields(
        packet,
        "results",
        "schema versions plan cases runs selection findings decisions " + scope,
        "delivery_ids",
        texts=scope,
    )
    require(packet["schema"] == "spydell.acceptance/v2", "unknown_results_schema")
    refs(packet.get("delivery_ids", []), "delivery_ids", key=text, empty=True)
    versions = mapping(packet["versions"], "versions")
    require(all(isinstance(v, str) for v in versions.values()), "versions")
    for group in ("findings", "decisions"):
        for _, record in items(packet[group], group, empty=True):
            mapping(record, group)
    for _, run in items(packet["runs"], "runs", empty=True):
        fields(run, "run", "doc digest sources trusted trusted_sources")
        doc = run["doc"]
        validate_run(doc)
        require(run["digest"] == digest(doc), "run_digest")
        require(all(doc[k] == packet[k] for k in scope.split()), "run_scope")
        require(isinstance(run["trusted"], bool), "trusted")
        require(not run["trusted"] or doc["versions"] == versions, "build_versions")
        refs(run["sources"], "sources", key=text)
        refs(
            run["trusted_sources"],
            "trusted_sources",
            run["sources"],
            key=text,
            empty=True,
        )
    plan = packet["plan"]
    for key, card in mapping(packet["cases"], "cases").items():
        require(key == digest(card), "case_digest")
    cards = {card["id"]: card for card in packet["cases"].values()}
    require(len(cards) == len(packet["cases"]), "duplicate_case")
    fields(
        plan,
        "plan",
        "schema catalog checks catalog_slice pins obligations exclusions document_digest tracked_tasks",
        "projection_digest",
    )
    inputs = dict(plan)
    inputs.pop("obligations")
    text(inputs.pop("document_digest"), "document_digest")
    refs(inputs.pop("tracked_tasks"), "tracked_tasks", key=text, empty=True)
    catalog = dict(mapping(inputs.pop("catalog_slice"), "catalog_slice"))
    catalog.pop("assets", None)
    # A fallback suite outside the pinned rules is omitted by plan.relevant.
    if catalog.get("fallback") not in catalog["suites"]:
        catalog.pop("fallback", None)
    validate(inputs, catalog, cards)
    require(
        isinstance(packet["selection"], list)
        and len(packet["selection"]) == len(plan["obligations"]),
        "selection.incomplete",
    )
    return cards
