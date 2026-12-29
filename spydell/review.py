"""Separate review command. Callers supply no recipients, rates or permissions."""

import hashlib
import re
import sqlite3
import sys
import time
from pathlib import Path

from . import review_budget as budget, review_routes as routespec
from .formats import decode_json
from .review_budget import Blocked, digest, name, require, transaction, units

PROBE = {"description": "Synthetic check. A requires four blue tiles. B reports four blue tiles. Compare A and B briefly."}
FAMILY = {"architecture", "contract", "data_loss"}
REASONS = FAMILY | {"risk", "dispute", "wave", "required"}
FIELDS = {"description", "code", "spec", "integration", "qa", "next", "final"}
UNSAFE = re.compile(
    r"(?i)@|://|(?:/Users/|/home/|[A-Z]:\\)|\d{7}|[a-z0-9_-]{32}|"
    r"password|secret|bearer|private key|api.?key|access.?token|sk-|"
    r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]"
)
ERRORS = (
    OSError,
    sqlite3.Error,
    TypeError,
    KeyError,
    ValueError,
    AttributeError,
    OverflowError,
    RecursionError,
)


def configure(commands):
    cli = commands.add_parser(
        "review", help="Run an independent review with permission and budget checks"
    )
    cli.add_argument(
        "request", help="JSON, - (stdin), providers, models, doctor, status, configure or test"
    )
    cli.add_argument("--provider", choices=("openrouter", "opencode-go"))
    cli.add_argument("--project", help="Project account to check or configure")
    cli.add_argument("--route", help="Review route for doctor or test")
    cli.add_argument("--auth", action="store_true", help="Check authentication without generating a response")


def binding(root):
    root = root.resolve(strict=True)
    require(root.is_dir())
    stat = root.stat()
    return digest([str(root), stat.st_dev, stat.st_ino])


def version(root, sources):
    """Fingerprint every declared source, including its project-relative path."""
    root = root.resolve(strict=True)
    require(isinstance(sources, list) and sources, "sources")
    hashes = {}
    for source in sources:
        path = root / source
        require(not Path(source).is_absolute() and ".." not in Path(source).parts)
        require(
            path.resolve() == path and path.is_file() and path.stat().st_nlink == 1,
            "sources",
        )
        with path.open("rb") as stream:
            hashes[source] = hashlib.file_digest(stream, "sha256").hexdigest()
    return digest(hashes)


def clean(material):
    """Positive control is the operator's digest of the *whole* sanitized bundle."""
    require(isinstance(material, dict) and material.keys() <= FIELDS, "materials")
    require("description" in material, "materials")
    for value in material.values():
        require(
            isinstance(value, str) and value.strip() and len(value) <= 4096, "materials"
        )
        require(not UNSAFE.search(value), "unsafe")
    return digest(material)


def _current(db, project, root):
    _, account, policy = budget.owner(db)
    require(project == account == policy["project"], "project")
    require(binding(root) in policy["roots"], "project")
    require(policy["purpose"] == "review" and type(policy["live"]) is bool)
    return policy


def _permission(policy):
    require(policy["enabled"] is True, "revoked")
    require(policy["start"] <= time.time() < policy["end"], "expired")


def _wave_inputs(policy, material):
    require(isinstance(material, dict) and policy.get("wave") in ("final", "next"), "integration")
    for field in ("integration", "qa", policy["wave"]):
        value = material.get(field)
        require(isinstance(value, str) and value.strip(), "integration")


def _version(root, policy, item):
    if policy.get("probe_only") is True:
        return digest(PROBE)
    return version(root, item["sources"])


def _part(root, policy, key, material, reasons):
    item = policy["parts"][name(key)]
    require(_version(root, policy, item) == item["version"], "version")
    require(item["enabled"] is True, "forbidden")
    if "wave" in reasons:
        _wave_inputs(policy, material)
    require(item["anonymous"] is True and clean(material) == item["clean"], "unsafe")
    require(material.keys() <= set(item["materials"]), "materials")
    require(
        isinstance(item["authors"], dict)
        and item["authors"]
        and all(name(a) for a in item["authors"]),
        "authors",
    )
    return item


def _eligible(item, route, reasons):
    require(isinstance(item["providers"], list) and isinstance(item["modes"], list))
    require(
        route["provider"] in item["providers"] and route["mode"] in item["modes"],
        "provider",
    )
    if route.get("allow_balance") is True:
        require("paid" in item["modes"], "price")
    if "routes" in item or "id" in route:
        allowed = item.get("routes")
        require(isinstance(allowed, list) and route.get("id") in allowed and "id" in route, "route")
    for field in ("upstream", "zero_retention"):
        if item.get(field):
            require(route.get(field) == item[field], "recipient")
    require(
        route["reviewer"].casefold() not in {a.casefold() for a in item["authors"]},
        "author",
    )
    families = {routespec.family(f) for f in item["authors"].values()}
    if reasons & FAMILY:
        require(
            "unknown" not in families
            and routespec.family(route["family"]) not in families | {"unknown"},
            "family",
        )


def _route(policy, route):
    for key in ("provider", "reviewer", "family"):
        name(route[key])
    require(route["transport"] in (("https", "operator") if policy["live"] else ("mock",)), "transport")
    routespec.validate(route)
    if "id" in route:
        require(sum(other.get("id") == route["id"] for other in policy["routes"]) == 1, "route")
        if route["transport"] == "https":
            routespec.endpoint(route)


def _send(route, payload, **checks):
    if route["transport"] == "mock":
        return {"status": route["result"], "amount": route["actual"]}
    from .review_transport import send

    return send(route, payload, **checks)


def bundle(parts):
    """Joint review needs confirmation that combining fragments is safe."""
    return digest({name(k): clean(v) for k, v in parts.items()})


def _subjects(policy, keys):
    for key in keys:
        yield digest([policy["live"], key, policy["parts"][key]["version"]])


def _findings(db, policy, keys):
    for subject in _subjects(policy, keys):
        match = db.execute(
            "SELECT 1 FROM subjects JOIN attempts USING(id) "
            "WHERE subject=? AND state='changes_requested'",
            (subject,),
        ).fetchone()
        require(not match, "resolve_findings")


def _require_settled(db, policy, keys):
    # Route order and generation can change while an older delivery is unresolved.
    for subject in _subjects(policy, keys):
        pending = db.execute(
            "SELECT 1 FROM subjects JOIN attempts USING(id) "
            "WHERE subject=? AND state IN ('reserved', 'sent', 'unknown')",
            (subject,),
        ).fetchone()
        require(not pending, "pending_attempt")


def _selected_route(root, route=None):
    from .agents import decision

    setting = decision(root, "review")
    require(setting["status"] != "unknown", "review_choice_required")
    require(setting["status"] == "available", "review_disabled")
    if route is None:
        return
    selected = setting["selected"]
    # Legacy automatic routes predate client selection and speak API only.
    require(route.get("client", "api") == selected["agent"], "client")
    for key in ("provider", "model"):
        require(not selected.get(key) or selected[key] == route[key], "provider")


def _attempt(path, root, policy, route, materials, reasons, exchange=None):
    keys = sorted(materials)
    payload = {"reasons": sorted(reasons), "parts": [materials[k] for k in keys]}
    if len(keys) > 1:
        require(bundle(materials) in policy.get("bundles", []), "unsafe_combination")
    versions = {k: policy["parts"][k]["version"] for k in keys}
    provider = {
        k: route[k] for k in ("provider", "model", "family", "reviewer", "transport")
    }
    if "id" in route:
        provider.update(route_id=route["id"], client=route["client"], upstream=route.get("upstream"),
                        via=route.get("via", []), protocol=route.get("protocol"),
                        terms=digest(route))
    attempt = digest(
        [policy["project"], versions, payload, provider, route.get("generation", 0)]
    )
    report = dict(
        provider,
        id=attempt,
        versions=versions,
        mode=route["mode"],
        independence="different_family" if reasons & FAMILY else "non_author",
        author_families={
            k: sorted(set(policy["parts"][k]["authors"].values())) for k in keys
        },
    )

    def verify(db):
        current = _current(db, policy["project"], root)
        _permission(current)
        _findings(db, current, keys)
        require(current == policy, "policy_changed")
        _route(current, route)
        _selected_route(root, route)
        for key in keys:
            _eligible(
                _part(root, current, key, materials[key], reasons), route, reasons
            )

    with transaction(path) as db:
        verify(db)
        prior = budget.entry(db, attempt)
        if prior:
            return dict(report, status=prior[0], amount=prior[1], reused=True)
        _require_settled(db, policy, keys)
        budget.reserve(db, policy, attempt, keys, route["maximum"])
        db.executemany(
            "INSERT INTO subjects VALUES(?,?)",
            ((attempt, subject) for subject in _subjects(policy, keys)),
        )
    started = False

    def begin_delivery():
        nonlocal started
        with transaction(path) as db:
            verify(db)
            budget.start(db, attempt)
        started = True

    # No write lock while the provider runs. Failures here cannot prove
    # non-delivery. Keep the durable upper bound until reconciliation.
    try:
        if route["transport"] == "operator":
            from copy import deepcopy
            from .review_transport import verdict

            # Only a trusted caller supplies the callback. Nothing executable in project JSON.
            proof = dict(report, maximum=route["maximum"])
            begin_delivery()
            try:
                receipt = exchange(deepcopy(proof), deepcopy(payload))
            except Exception:
                raise Blocked("operator_failed") from None
            require(receipt["confirmation"] == proof, "receipt")
            reply = verdict(receipt, payload, units(receipt["amount"]))
        elif route["transport"] == "https":
            # Never mark an account/catalogue GET as delivery of review material.
            reply = _send(route, payload, before_post=begin_delivery)
            if "billing_source" in reply:
                report.update(billing_source=reply["billing_source"], balance_charge=reply["balance_charge"])
            if reply.get("reason"):
                report["reason"] = reply["reason"]
        else:
            begin_delivery()
            reply = _send(route, payload)
        status = reply["status"]
        if not started:
            require(status == "unavailable" and units(reply["amount"]) == 0)
            budget.settle(path, attempt, 0, "cancelled")
            return dict(report, status=status, amount=0)
        require(status in {"reviewed", "changes_requested", "partial", "unavailable"})
        amount = units(reply["amount"])
        budget.settle(path, attempt, amount, status)
    except (*ERRORS, ImportError, RuntimeError):
        if not started:
            budget.settle(path, attempt, 0, "cancelled")
            raise
        budget.uncertain(path, attempt)
        return dict(report, status="unknown", amount=route["maximum"])
    if policy["live"] and isinstance(reply.get("summary"), str):
        report["summary"] = reply["summary"]
    return dict(report, status=status, amount=amount)


def _internal(policy, parts, reasons, root):
    if reasons != {"wave"} or not policy.get("internal"):
        return None
    review = policy["internal"]
    require(
        review["approved"] is True
        and review["qa_passed"] is True
        and review["integration"] is True
        and review["wave"] == policy["wave"],
        "internal",
    )
    reviewer = name(review["reviewer"])
    versions = {}
    for key, material in parts.items():
        _wave_inputs(policy, material)
        item = policy["parts"][key]
        require(
            isinstance(item["authors"], dict)
            and item["authors"]
            and reviewer.casefold()
            not in {name(a).casefold() for a in item["authors"]},
            "author",
        )
        versions[key] = version(root, item["sources"])
        require(versions[key] == item["version"], "version")
    require(versions == review["versions"], "version")
    return {"reviewer": reviewer, "versions": versions}


def _execute(root, request, report, *, operator=None, probe=None):
    require(request.keys() == {"project", "reasons", "parts"})
    root = root.resolve(strict=True)
    path = budget.location(request["project"])
    require(not path.resolve().is_relative_to(root), "unsafe_account")
    parts = request["parts"]
    require(isinstance(parts, dict) and parts and isinstance(request["reasons"], list))
    with transaction(path) as db:
        policy = _current(db, request["project"], root)
    if probe is not None:
        require(policy.get("probe_only") is True and policy["live"] is True
                and len(policy["routes"]) == 1 and policy["routes"][0].get("id") == probe
                and policy["routes"][0]["transport"] == "https", "probe_not_approved")
    else:
        require(not policy.get("probe_only"), "probe_not_approved")
    reasons = set(request["reasons"])
    for key in parts:
        reasons.update(policy["parts"][name(key)]["reasons"])
    require(reasons <= REASONS)
    for key in parts:
        require(reasons <= set(policy["parts"][key]["allowed_reasons"]), "scope")
    report.update(
        simulation=not policy["live"],
        reasons=sorted(reasons),
        revision=policy["revision"],
    )
    if not reasons:
        report["status"] = "not_required"
        return
    if "wave" in reasons:
        require(set(policy["wave_parts"]) == parts.keys(), "wave_scope")

    with transaction(path) as db:
        try:
            _findings(db, policy, parts)
        except Blocked:
            report.update(status="changes_requested", gaps=["resolve_findings"])
            return
    gaps = report["gaps"]
    issues = report["issues"]
    permitted = {}
    routes = []
    try:
        _permission(policy)
        for key, material in parts.items():
            try:
                permitted[key] = _part(root, policy, key, material, reasons)
            except Blocked as error:
                issues.append({"part": key, "reason": str(error)})
        for route in policy["routes"]:
            try:
                if operator is not None:
                    if route["transport"] != "operator" or route.get("id") != operator[0]:
                        continue
                elif route["transport"] == "operator":
                    issues.append({"reason": "operator_required"})
                    continue
                _route(policy, route)
                _selected_route(root, route)
                eligible = set()
                for key, item in permitted.items():
                    try:
                        _eligible(item, route, reasons)
                        eligible.add(key)
                    except Blocked as error:
                        issues.append({"part": key, "reason": str(error)})
                if eligible:
                    routes.append((eligible, route))
            except Blocked as error:
                issues.append({"reason": str(error)})
    except Blocked as error:
        issues.append({"reason": str(error)})

    # Prefer one joint review over fragmented conclusions. Each permission
    # covers only its own material. Never forward another part's excluded code.
    pending = set(parts)
    complete = False
    reviewed_routes = []
    for eligible, route in sorted(routes, key=lambda pair: -len(pair[0])):
        selected = pending & eligible
        if not selected:
            continue
        try:
            result = _attempt(
                path, root, policy, route, {k: parts[k] for k in selected}, reasons,
                operator[1] if operator else None,
            )
        except Blocked as error:
            if str(error) in {"pending_attempt", "review_choice_required", "review_disabled"}:
                gaps.append(str(error))
                break
            issues.append({"reason": str(error)})
            if str(error) in {
                "policy_changed",
                "revoked",
                "expired",
                "version",
                "project",
            }:
                break
            continue
        report["attempts"].append(result)
        state = result["status"]
        if state in {"reserved", "sent", "unknown"}:
            gaps.append("pending_attempt")
            break
        if state == "changes_requested":
            report["status"] = state
            gaps.append("resolve_findings")
            break
        if state == "partial":
            gaps.append("partial")
            break
        if state == "reviewed":
            reviewed_routes.append(route)
            pending -= {k for k in selected if permitted[k]["sufficient"] is True}
            complete = selected == parts.keys() and not pending
            if selected & pending:
                gaps.append("insufficient")
                break
            if not pending:
                break

    with transaction(path) as db:
        current = _current(db, request["project"], root)
        require(current == policy, "policy_changed")
        if report["status"] != "changes_requested":
            _findings(db, current, parts)
            if not gaps:
                _require_settled(db, current, parts)
        if reviewed_routes:
            _permission(current)
            for route in reviewed_routes:
                _selected_route(root, route)
        for key in parts.keys() - pending:
            item = policy["parts"][key]
            require(item["version"] == _version(root, policy, item), "version")

    if complete:
        report.update(status="reviewed", external=policy["live"])
        return
    if not gaps:
        _selected_route(root)
        substitute = _internal(policy, parts, reasons, root)
        if substitute:
            report.update(status="internal", internal=substitute)
            return
    gaps.extend(sorted(pending))
    if len(parts) > 1:
        gaps.append("interaction")
    if not issues and not report["attempts"]:
        issues.append({"reason": "no_provider"})


def operator_review(root, request, route_id, exchange):
    """Trusted operator entry point. No project-controlled commands or receipt files."""
    require(callable(exchange))
    return _run({"root": root}, operator=(name(route_id), exchange), request=request)


def run(args):
    if args.get("request") == "test":
        if not args.get("project") or not args.get("route") or args.get("provider") or args.get("auth"):
            return {"status": "open", "gaps": ["probe_not_approved"], "external": False}
        return _run(args, probe=args["route"])
    if any(args.get(k) for k in ("project", "route", "provider", "auth")):
        return {"status": "open", "gaps": ["diagnostic_flags_only"], "external": False}
    return _run(args)


def _run(args, *, operator=None, request=None, probe=None):
    report = {
        "simulation": True,
        "status": "open",
        "external": False,
        "attempts": [],
        "gaps": [],
        "issues": [],
    }
    try:
        require(not args.get("planning_root") and not args.get("store"), "root_only")
        from .agents import decision

        available = decision(Path(args["root"]), "review")
        if available["status"] == "unknown":
            report["gaps"].append("review_choice_required")
            report["question"] = available["question"]
            return report
        if available["status"] in ("unavailable", "invalid", "current"):
            if available["status"] == "current":
                report.update(status="not_required", reason="current_model")
            elif available["status"] == "unavailable":
                report.update(status="not_required", reason="owner_disabled")
            else:
                report["gaps"].append("invalid_agent_preferences")
            return report
        if probe is not None:
            report.update(probe=True, generation=None)
            request = dict(project=name(args["project"]), reasons=["risk"], parts={"probe": PROBE.copy()})
            _execute(args["root"], request, report, probe=name(probe))
            report["external"] = False
            if report["attempts"]:
                attempt = report["attempts"][0]
                if attempt["status"] in ("reviewed", "changes_requested", "partial"):
                    report["generation"] = True
                elif attempt["status"] in ("unavailable", "cancelled"):
                    report["generation"] = False
            return report
        if operator is not None:
            _execute(args["root"], request, report, operator=operator)
            return report
        source = args["request"]
        if source == "-":
            raw = sys.stdin.read(65537)
        else:
            with Path(source).open(encoding="utf-8") as stream:
                raw = stream.read(65537)
        require(len(raw) <= 65536)
        _execute(args["root"], decode_json(raw), report)
    except Blocked as error:
        report["gaps"].append(str(error))
    except ERRORS:
        report["gaps"].append("unverified_request_or_account")
    return report
