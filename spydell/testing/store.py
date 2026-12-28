"""Read only project inputs. No state database is opened by plan or render."""

import hashlib

from .. import trace
from ..formats import decode_json
from ..readiness import revision
from ..state import identifier
from .plan import compile_plan, digest, relevant


from .inputs import local, read_yaml


def pins_for(root, plan, catalog, cards, assets):
    subset = relevant(plan, catalog, cards)
    for group in ("bindings", "rules"):
        for item in subset[group].values():
            for kind in ("collection", "data", "environment_template"):
                if item.get(kind):
                    name = item[kind]
                    assets[name] = (
                        "sha256:"
                        + hashlib.sha256(local(root, name).read_bytes()).hexdigest()
                    )
    if assets:
        subset["assets"] = assets
    return subset, {
        "catalog_slice": digest(subset),
        "cases": {k: digest(c) for k, c in cards.items()},
    }


def load(
    project, change, *, preview=False, proposed=None, matrix_text=None, inventory=False
):
    try:
        return _load(project, change, preview, proposed, matrix_text, inventory)
    except (TypeError, KeyError, AttributeError, IndexError) as exc:
        raise ValueError(f"testing.yaml: invalid field {exc}") from exc


def _load(project, change, preview, proposed, matrix_text, inventory):
    directory = local(project.planning, "openspec/changes/" + identifier(change))
    if not directory.is_dir():
        raise ValueError("unknown_change")
    path = local(directory, "acceptance/testing.yaml")
    results = local(directory, trace.RESULTS)
    legacy = any((directory / f).exists() for f in (trace.QA, trace.TECHNICAL))
    if results.exists() and legacy:
        raise ValueError("mixed_results")
    current = revision(directory)
    if proposed is None and not path.exists():
        if results.exists() and not (inventory and not results.read_bytes().strip()):
            report = decode_json(results.read_text())
            if not isinstance(report, dict) or "schema" in report:
                raise ValueError("missing_plan")
            trace._structured(results)
        return {"mode": "legacy", "change": change, "revision": current}
    if legacy:
        raise ValueError("legacy_results_present")
    if results.exists():
        raw = results.read_text()
        report = decode_json(raw) if raw.strip() else {}
        if not isinstance(report, dict) or "schema" not in report:
            raise ValueError("legacy_results_present")
        if report["schema"] != "spydell.acceptance/v2":
            raise ValueError("unknown_results_schema")
    plan = proposed if proposed is not None else read_yaml(path, "spydell.plan/v2")
    if not preview and "projection_digest" in plan:
        from .projection import check_projection

        cases = local(directory, "acceptance/qa-plan.md")
        source = cases.read_bytes().decode() if cases.is_file() else ""
        check_projection(source, plan)
    catalog_path = local(project.root, plan["catalog"])
    catalog = read_yaml(catalog_path, "spydell.catalog/v1")
    cards = {}
    for item in plan["checks"].values():
        if key := item.get("case"):
            cards[key] = read_yaml(
                local(catalog_path.parent, "cases/" + identifier(key) + ".yaml"),
                "spydell.case/v1",
            )
    scenarios, bodies = scenario_inputs(directory, matrix_text, preview)
    from .schema import validate

    validate(plan, catalog, cards)
    assets = {}
    subset, pins = pins_for(project.root, plan, catalog, cards, assets)
    if not preview and pins != plan["pins"]:
        raise ValueError("stale_inputs: pins")
    rows = compile_plan(
        dict(plan, pins=pins), catalog, cards, scenarios, bodies, assets
    )
    state = {
        "mode": "v2",
        "project": catalog["project"],
        "change": change,
        "revision": current,
        "obligations": rows,
        "cards": cards,
        "catalog": catalog,
        "catalog_slice": subset,
        "plan": plan,
        "pins": pins,
    }
    if not preview and "projection_digest" in plan:
        from .projection import verify_projection

        verify_projection(project, cases, source, state)
    if current != revision(directory):
        raise ValueError("plan_changed")
    return state


def scenario_inputs(directory, matrix_text=None, preview=False):
    scenarios, bodies, entries = {}, {}, {}
    matrix = trace.Trace(directory, matrix_text=matrix_text)
    errors = trace.inspect(directory, index=matrix, collect=entries)
    if preview:
        errors = [e for e in errors if not e.endswith("в qa-plan.md")]
    files = {}
    for item, links in entries.items():
        if item.path not in files:
            files[item.path] = local(directory, item.path).read_text().splitlines()
        lines = files[item.path]
        stop = next(
            (i for i in matrix.headings[item.path] if i > item.line), len(lines) + 1
        )
        for _, row in links:
            for key in matrix.checks(trace.test_name(row))[0]:
                scenarios.setdefault(key, []).append(
                    [item.path, item.requirement, item.title]
                )
                bodies.setdefault(key, []).append(
                    digest(lines[item.line - 1 : stop - 1])
                )
    if errors:
        raise ValueError(str(errors))
    return scenarios, bodies
