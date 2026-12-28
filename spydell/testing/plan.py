"""Pure plan projection. Test selection never changes the acceptance denominator."""

import hashlib
import json

from .evidence import execution_parameters


def digest(value):
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return "sha256:" + hashlib.sha256(raw.encode()).hexdigest()


def relevant(plan, catalog, cards):
    checks = plan["checks"].values()
    rules = {c["rule"] for c in checks}
    components = {k for r in rules for k in catalog["rules"][r]["components"]}
    pending = list(components)
    while pending:
        for dep in catalog["components"][pending.pop()].get("depends_on", []):
            if dep not in components:
                pending.append(dep)
                components.add(dep)
    wanted = dict(
        components=components,
        rules=rules,
        bindings={c.get("binding") for c in checks},
        fixtures={k for c in cards.values() for k in c["preconditions"]},
        cleanups={c["cleanup"] for c in cards.values()},
        environments={k for c in checks for k in c["environments"]},
    )
    subset = dict(catalog)
    for group, keys in wanted.items():
        subset[group] = {k: v for k, v in catalog.get(group, {}).items() if k in keys}
    subset["suites"] = {
        k: [r for r in members if r in rules]
        for k, members in catalog["suites"].items()
        if rules.intersection(members)
    }
    return subset


def compile_plan(plan, catalog, cards, scenarios, bodies, assets):
    if set(plan["checks"]) != set(scenarios):
        raise ValueError("matrix_mismatch: checks")
    pins = plan["pins"]
    rows = []
    for name, check in sorted(plan["checks"].items()):
        if check.get("executor") in ("human", "agent") and execution_parameters(check):
            raise ValueError(
                f"checks.{name}.parameters: use case.data for visible inputs"
            )
        binding = catalog["bindings"].get(check.get("binding"), {})
        rule = catalog["rules"][check["rule"]]
        card = cards.get(check.get("case"))
        resources = [
            assets[v]
            for part in (rule, binding)
            for k, v in sorted(part.items())
            if k in ("collection", "data", "environment_template")
        ]
        if card:
            resources.extend(catalog["fixtures"][k] for k in card["preconditions"])
            resources.append(catalog["cleanups"][card["cleanup"]])
        for env in sorted(set(check["environments"])):
            rows.append(
                dict(
                    check_id=name,
                    environment=env,
                    stage=check["stage"],
                    method=binding.get("method") or check.get("method"),
                    executor=check.get("executor", "runner"),
                    rule=check["rule"],
                    **({"owner": check["owner"]} if "owner" in check else {}),
                    case=check.get("case"),
                    case_revision=pins["cases"].get(check.get("case")),
                    scenarios=scenarios[name],
                )
            )
            rows[-1]["fingerprint"] = digest(
                [
                    rows[-1],
                    bodies[name],
                    dict(check, environments=[env]),
                    binding,
                    rule,
                    resources,
                    catalog["environments"][env],
                ]
            )
    return rows
