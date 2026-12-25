"""Structural and cross-reference checks for decoded testing documents."""

from graphlib import CycleError, TopologicalSorter
import re

from ..trace import CASE, check_ids


ID = r"[a-z][a-z0-9._-]*"
EXECUTORS = ("human", "agent", "runner")
API_PATHS = "collection data environment_template"
API_IDS = "consumer provider contract"
API = API_PATHS + " " + API_IDS


def require(condition, path, reason="invalid value"):
    if not condition:
        raise ValueError(f"{path}: {reason}")


def text(value, path):
    require(isinstance(value, str) and value.strip(), path, "expected non-empty text")


def identifier(value, path):
    text(value, path)
    require(re.fullmatch(ID, value), path, "invalid identifier")


def test_id(value, path):
    text(value, path)
    ids, notes = check_ids(value)
    require(not notes and list(ids) == [value], path, "expected a single test ID")


def rule_id(value, path):
    text(value, path)
    require(re.fullmatch(rf"{ID}(?:/{ID})+", value), path, "invalid rule key")


def relative(value, path, pattern=False):
    text(value, path)
    require(not any(c in value for c in "\\:\x00"), path, "invalid path")
    for segment in value.split("/"):
        require(
            segment not in ("", ".", ".."), path, "expected a project-relative path"
        )
        require(
            "*" not in segment or pattern and ("**" not in segment or segment == "**"),
            path,
            "invalid wildcard",
        )


def mapping(value, path):
    require(
        isinstance(value, dict) and all(isinstance(k, str) for k in value),
        path,
        "expected mapping",
    )
    return value


def fields(obj, path, required, optional="", ids="", texts=""):
    mapping(obj, path)
    for key in required.split():
        require(key in obj, f"{path}.{key}", "missing field")
    for key in obj:
        where = f"{path}.{key}"
        require(key in required.split() + optional.split(), where, "unknown field")
        if key in ids.split():
            identifier(obj[key], where)
        if key in texts.split():
            text(obj[key], where)


def items(values, path, empty=False):
    require(isinstance(values, list) and (empty or values), path, "expected list")
    return enumerate(values)


def ref(value, path, table):
    text(value, path)
    require(value in table, path, "unresolved reference")


def refs(values, path, table=None, key=identifier, empty=False):
    for i, value in items(values, path, empty):
        where = f"{path}[{i}]"
        key(value, where)
        if table is not None:
            ref(value, where, table)


def entries(table, path, key=identifier):
    for name, value in mapping(table, path).items():
        where = f"{path}.{name}"
        key(name, where)
        yield name, value, where


def validate_card(name, card, path, catalog):
    fields(
        card,
        path,
        "schema id title role goal source preconditions allowed steps stop cleanup",
        "data environment",
        "id cleanup",
        "title role goal stop",
    )
    require(card["schema"] == "spydell.case/v1", path + ".schema")
    require(card["id"] == name, path + ".id", "case ID mismatch")
    ref(card["source"], path + ".source", catalog["rules"])
    refs(
        card["preconditions"], path + ".preconditions", catalog["fixtures"], empty=True
    )
    ref(card["cleanup"], path + ".cleanup", catalog["cleanups"])
    refs(card["allowed"], path + ".allowed", EXECUTORS)
    if "environment" in card:
        ref(card["environment"], path + ".environment", catalog["environments"])
    seen = set()
    for i, step in items(card["steps"], path + ".steps"):
        where = f"{path}.steps[{i}]"
        fields(
            step,
            where,
            "id action expect observe",
            ids="id",
            texts="action expect observe",
        )
        require(step["id"] not in seen, where + ".id", "duplicate step")
        seen.add(step["id"])


def validate_catalog(catalog, path, *, inventory=False):
    tables = "components rules fixtures cleanups environments bindings suites"
    fields(catalog, path, "schema project " + tables, "fallback", "project")
    require(catalog["schema"] == "spydell.catalog/v1", path + ".schema")
    for key in tables.split():
        mapping(catalog[key], path + "." + key)
    # Legacy inventory reports missing links and cards without admitting a plan.
    known_components = None if inventory else catalog["components"]
    for _, component, p in entries(catalog["components"], path + ".components"):
        fields(component, p, "paths", "depends_on consumers")
        for i, value in items(component["paths"], p + ".paths"):
            relative(value, f"{p}.paths[{i}]", pattern=True)
        refs(
            component.get("depends_on", []),
            p + ".depends_on",
            known_components,
            empty=True,
        )
        require(
            component.get("consumers", "unknown") in ("complete", "partial", "unknown"),
            p + ".consumers",
        )
    for key, required, optional in (
        ("fixtures", "setup resource", ""),
        ("cleanups", "runner resource", ""),
        ("environments", "target", "browser exclusive"),
    ):
        for _, obj, p in entries(catalog[key], path + "." + key):
            fields(obj, p, required, optional, required + " " + optional)
    for _, binding, p in entries(catalog["bindings"], path + ".bindings"):
        api = "collection" in binding or binding.get("method") in (
            "api",
            "api_collection",
            "collection",
        )
        fields(
            binding,
            p,
            "method runner " + (API if api else "test"),
            "test channel" if api else "",
            "method runner " + API_IDS,
            "test",
        )
        if api:
            require(binding.get("channel", "api") in ("api", "event"), p + ".channel")
            for field in API_PATHS.split():
                relative(binding[field], p + "." + field)
    for _, rule, p in entries(catalog["rules"], path + ".rules", rule_id):
        fields(
            rule,
            p,
            "components surfaces risk reason",
            "cards checks participants real " + API,
            API_IDS,
            "reason",
        )
        refs(rule["components"], p + ".components", known_components)
        refs(
            rule["surfaces"],
            p + ".surfaces",
            ("user_path", "integration", "public_api", "internal"),
        )
        surfaces = rule["surfaces"]
        require("internal" not in surfaces or surfaces == ["internal"], p + ".surfaces")
        require(
            rule["risk"] in ("ordinary", "critical", "high_boundary", "unknown"),
            p + ".risk",
        )
        refs(
            rule.get("cards", []),
            p + ".cards",
            empty=inventory or "user_path" not in surfaces,
        )
        refs(rule.get("checks", []), p + ".checks", key=test_id, empty=True)
        if "participants" in rule or "integration" in surfaces:
            refs(rule.get("participants"), p + ".participants")
            require(len(set(rule["participants"])) >= 2, p + ".participants")
        if "real" in rule or "integration" in surfaces:
            if not isinstance(rule.get("real"), bool):
                text(rule.get("real"), p + ".real")
        if "public_api" in surfaces:
            require("collection" in rule, p + ".collection", "missing collection")
        for field in API_PATHS.split():
            if field in rule:
                relative(rule[field], p + "." + field)
    for _, suite, p in entries(catalog["suites"], path + ".suites"):
        refs(suite, p, catalog["rules"], rule_id)
    if "fallback" in catalog:
        ref(catalog["fallback"], path + ".fallback", catalog["suites"])


def validate(plan, catalog, cards):
    """Validate all declarations and the cards loaded for this package."""
    path = "acceptance/testing.yaml"
    fields(
        plan,
        path,
        "schema catalog pins checks exclusions",
        "projection_digest",
        texts="projection_digest",
    )
    require(plan["schema"] == "spydell.plan/v2", path + ".schema")
    relative(plan["catalog"], path + ".catalog")
    fields(plan["pins"], path + ".pins", "catalog_slice cases", texts="catalog_slice")
    for _, pin, p in entries(plan["pins"]["cases"], path + ".pins.cases"):
        text(pin, p)
    for i, item in items(plan["exclusions"], path + ".exclusions", empty=True):
        names = "object reason basis revisit"
        fields(item, f"{path}.exclusions[{i}]", names, texts=names)
    validate_catalog(catalog, plan["catalog"])
    for name, card, p in entries(cards, "cases"):
        validate_card(
            name,
            card,
            plan["catalog"].rsplit("/", 1)[0] + f"/cases/{name}.yaml",
            catalog,
        )
    checks = plan["checks"]
    graph = TopologicalSorter()
    for name, check, p in entries(checks, path + ".checks", test_id):
        fields(
            check,
            p,
            "rule environments stage",
            "binding case executor method independent_from depends_on parameters owner",
            "binding case stage method owner",
        )
        ref(check["rule"], p + ".rule", catalog["rules"])
        refs(check["environments"], p + ".environments", catalog["environments"])
        executor = check.get("executor", "runner")
        require(executor in EXECUTORS, p + ".executor")
        if "parameters" in check:
            mapping(check["parameters"], p + ".parameters")
        if "case" in check or CASE.fullmatch(name):
            ref(check.get("case"), p + ".case", cards)
            card = cards[check["case"]]
            if "environment" in card:
                require(
                    set(check["environments"]) == {card["environment"]},
                    p + ".environments",
                )
            rule = catalog["rules"][check["rule"]]
            require(
                card["source"] == check["rule"]
                and check["case"] in rule.get("cards", []),
                p + ".case",
                "case source or rule.cards mismatch",
            )
            require(
                executor in card["allowed"],
                p + ".executor",
                "executor outside case.allowed",
            )
        if "binding" in check:
            ref(check["binding"], p + ".binding", catalog["bindings"])
            method = catalog["bindings"][check["binding"]]["method"]
            require(
                check.get("method", method) == method, p + ".method", "binding mismatch"
            )
        else:
            require(
                CASE.fullmatch(name) and executor in ("human", "agent"),
                p + ".binding",
                "automatic check requires binding",
            )
            require("method" in check, p + ".method", "missing manual method")
        for key in ("depends_on", "independent_from"):
            refs(check.get(key, []), p + "." + key, checks, test_id, empty=True)
        require(name not in check.get("independent_from", []), p + ".independent_from")
        graph.add(name, *check.get("depends_on", []))
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError(f"{path}.checks.{exc.args[1][0]}.depends_on: cycle") from exc
