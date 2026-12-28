"""Reconcile project adapter facts against the planned API boundary (test-suites REQ7)."""

from .schema import API


def _present(value):
    return isinstance(value, str) and bool(value.strip())


def _requires_real(method, rule):
    return method == "real_integration" or (
        method == "integration" and rule.get("real") is True
    )


def _expected(binding, rule, versions, check_id):
    if _requires_real(binding.get("method"), rule):
        names = rule.get("participants", [])
        if len(set(names)) < 2 or not all(_present(versions.get(k)) for k in names):
            return {}
        return {"participants": {k: versions[k] for k in names}}
    if "collection" not in binding:
        return {}
    consumer, provider, contract = (
        binding[k] for k in ("consumer", "provider", "contract")
    )
    if consumer == provider:
        return {}
    if not all(_present(versions.get(k)) for k in (consumer, provider, contract)):
        return {}
    return {
        "participants": {k: versions[k] for k in (consumer, provider)},
        "contract": {
            "id": contract,
            "version": versions[contract],
            "operation": binding.get("test", check_id),
        },
    }


def _mismatch(binding, rule, versions, attempt, api):
    if attempt.get("real") is not True or attempt.get("substitutes") != []:
        return "missing_real_pair"
    if api:
        if "collection" not in binding or any(
            binding.get(k) != rule[k] for k in API.split() if k in rule
        ):
            return "wrong_binding"
        if attempt.get("channel") != binding.get("channel", "api"):
            return "wrong_channel"
        if not _present(attempt.get("provider_state")):
            return "missing_provider_state"
    elif rule.get("real") is False:
        return "missing_real_pair"
    expected = _expected(binding, rule, versions, attempt["check_id"])
    if not expected:
        return "missing_versions"
    for key, value in expected.items():
        if attempt.get(key) != value:
            return "wrong_" + key


CHECKS = {
    "negative_control": "weak_collection",
    "shape": "shape_mismatch",
    "semantic": "semantic_mismatch",
    "readback": "wrong_effect",
}


EVENT_CHECKS = {
    **CHECKS,
    "delivery": "delivery_failed",
    "order": "wrong_order",
    "repeat": "repeat_failed",
}


def _effects(attempt):
    value = attempt.get("effect")
    checks = EVENT_CHECKS if attempt.get("channel") == "event" else CHECKS
    if not isinstance(value, dict):
        return {}
    return {k: value[k] for k in checks if value.get(k) in ("passed", "failed")}


def failed_effect(attempt):
    """A trusted API observation can contradict the adapter's exit status."""
    return attempt["method"] in ("api", "api_collection", "collection") and (
        "failed" in _effects(attempt).values()
    )


def public_facts(catalog, check, versions, attempt):
    """Only copy identity fields already present in the pinned plan and build."""
    binding = catalog["bindings"].get(check.get("binding"), {})
    rule = catalog["rules"].get(check.get("rule"), {})
    if not _requires_real(binding.get("method"), rule) and "collection" not in binding:
        return {}
    expected = _expected(binding, rule, versions, attempt["check_id"])
    facts = {k: v for k, v in expected.items() if attempt.get(k) == v}
    substitutes = attempt.get("substitutes")
    if isinstance(substitutes, list):
        facts["substitutes"] = [
            {"role": item["role"], "kind": item["kind"]}
            if isinstance(item, dict)
            and item.get("role") in ("consumer", "provider", "dependency")
            and item.get("kind") in ("stub", "mock", "fake", "spy", "simulator")
            else {"role": "unknown", "kind": "unknown"}
            for item in substitutes
        ]
    if "collection" in binding:
        facts["effect"] = _effects(attempt)
    return facts


def reconcile(state, row, versions, attempt, outcome):
    if outcome["status"] not in ("passed", "failed"):
        return outcome
    api = row["method"] in ("api", "api_collection", "collection")
    rule = state["catalog"]["rules"][row["rule"]]
    if not api and not _requires_real(row["method"], rule):
        return outcome
    check = state["plan"]["checks"][row["check_id"]]
    binding = state["catalog"]["bindings"].get(check.get("binding"), {})
    problem = _mismatch(binding, rule, versions, attempt, api)
    if problem:
        return {"status": "missing", "reason": problem}
    if not api:
        return outcome
    effect = _effects(attempt)
    checks = EVENT_CHECKS if attempt["channel"] == "event" else CHECKS
    for name, reason in checks.items():
        if effect.get(name) == "failed":
            return {"status": "failed", "reason": reason, "effect": effect}
    if effect.keys() != checks.keys():
        return {"status": "missing", "reason": "missing_effect", "effect": effect}
    return dict(outcome, effect=effect)
