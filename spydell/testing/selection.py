"""Read-only views over one fully validated plan."""

from collections import defaultdict

from .impact import inventory
from .schema import API, fields, require, text

VIEWS = ("quick", "change", "regression", "release", "exploration")


def _cost(checks):
    costs = {}
    for key, check in checks.items():
        params = check.get("parameters", {})
        if "detects" in params:
            text(params["detects"], f"checks.{key}.parameters.detects")
        costs[key] = params.get("cost")
        if "cost" not in params:
            continue
        path = f"checks.{key}.parameters.cost"
        cost = costs[key]
        fields(
            cost, path, "basis", "setup design machine human wait retry", texts="basis"
        )
        require(len(cost) > 1, path, "expected at least one estimate")
        for kind, span in cost.items():
            if kind != "basis":
                require(
                    isinstance(span, list)
                    and len(span) == 2
                    and all(type(n) in (float, int) for n in span)
                    and 0 <= span[0] <= span[1],
                    path + "." + kind,
                    "expected [min, max] in minutes",
                )
    return costs


def _matches_api(state, rule, row):
    check = state["plan"]["checks"][row["check_id"]]
    binding = state["catalog"]["bindings"].get(check.get("binding"), {})
    return (
        row["method"] in ("api", "api_collection", "collection")
        and row["executor"] == "runner"
        and all(binding.get(k) == rule[k] for k in API.split() if k in rule)
    )


def _missing_boundary(rule, rows):
    return "integration" in rule["surfaces"] and not any(
        (row["method"] == "real_integration" and rule["real"] is not False)
        or (row["method"] == "integration" and rule["real"] is True)
        for row in rows
    )


def _coverage(state, grouped, selected):
    for key in sorted(grouped.keys() | selected.keys()):
        rule = state["catalog"]["rules"][key]
        rows = grouped.get(key, [])
        if not rows:
            yield {"code": "unplanned_rule", "rule": key}
        if rule["risk"] == "unknown":
            yield {"code": "unknown_risk", "rule": key}
        if "user_path" in rule["surfaces"] and not any(
            row["method"] in ("direct_ui", "direct_cli") and row["case"] for row in rows
        ):
            yield {"code": "missing_direct", "rule": key}
        if rule["risk"] in ("critical", "high_boundary") and not any(
            row["method"] == "e2e" and row["executor"] == "runner" for row in rows
        ):
            yield {"code": "missing_e2e", "rule": key}
        if _missing_boundary(rule, rows):
            yield {"code": "missing_real_integration", "rule": key}
        if "public_api" in rule["surfaces"] and not any(
            _matches_api(state, rule, row) for row in rows
        ):
            yield {"code": "missing_collection", "rule": key}


def select(project, state, args):
    suites = state["catalog"]["suites"]
    view, suite = args.get("view"), args.get("suite")
    require(view is None or view in VIEWS, "view", "unknown view")
    require(suite is None or suite in suites, "suite", "unknown suite")
    costs = _cost(state["plan"]["checks"])
    diff = view == "change" or "base" in args
    full = not view and not suite and not diff
    reasons = defaultdict(set)
    impact = inventory(project, state, args) if diff else {}
    gaps = list(impact.get("gaps", []))
    fallback = impact.get("fallback")
    affected = impact.get("affected", {})
    for rule in affected:
        reasons[rule].add("change")
    named_view = view if view in ("quick", "regression", "release") else None
    if named_view and named_view not in suites:
        gaps.append({"code": "missing_suite", "suite": view})
    planned = defaultdict(list)
    for row in state["obligations"]:
        planned[row["rule"]].append(row)
    if not impact.get("gaps") and any(
        _missing_boundary(state["catalog"]["rules"][key], planned.get(key, []))
        for key in affected
    ):
        fallback = state["catalog"].get("fallback")
        if not fallback:
            gaps.append({"code": "missing_fallback"})
    for name in sorted(suites):
        if full or name in (suite, named_view, fallback):
            for rule in suites[name]:
                if full and rule not in planned:
                    continue
                reasons[rule].add("suite:" + name)
                if name == fallback:
                    reasons[rule].add("fallback:" + name)
    gaps.extend(_coverage(state, planned, reasons))
    rows = []
    by_check = {}
    for row in state["obligations"]:
        key = row["rule"]
        check = row["check_id"]
        params = state["plan"]["checks"][check].get("parameters", {})
        include = reasons[key].copy()
        if full:
            include.add("plan")
        if (full or view == "exploration") and "exploration" in params:
            include.add("exploration")
        if include:
            rows.append(row)
            rule = state["catalog"]["rules"][key]
            include.update({rule["reason"], "risk:" + rule["risk"]})
            if "detects" in params:
                include.add(params["detects"])
            by_check[check] = sorted(include)
    return {
        **{k: state[k] for k in ("project", "change", "mode", "revision")},
        "obligations": rows,
        "total": len(state["obligations"]),
        "reasons": by_check,
        "gaps": gaps,
        "exclusions": state["plan"]["exclusions"],
        "cost": {key: costs[key] for key in by_check},
        "required_cards": impact.get("required_cards", []),
        "base": impact.get("base"),
        "affected": affected,
        "fallback": fallback,
    }
