"""Separate review command. Callers supply no recipients, rates or permissions."""

import hashlib
import re
import sqlite3
import sys
import time
from pathlib import Path

from . import review_budget as budget
from .formats import decode_json
from .review_budget import Blocked, digest, name, require, transaction, units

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
        "review", help="Отдельное ревью с проверкой разрешения и бюджета"
    )
    cli.add_argument(
        "request", help="JSON с материалами или - для чтения со стандартного ввода"
    )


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
    require(policy["wave"] in {"final", "next"}, "integration")
    for field in ("integration", "qa", policy["wave"]):
        value = material.get(field)
        require(isinstance(value, str) and value.strip(), "integration")


def _part(root, policy, key, material, reasons):
    item = policy["parts"][name(key)]
    require(version(root, item["sources"]) == item["version"], "version")
    require(item["enabled"] is True, "forbidden")
    require(item["anonymous"] is True and clean(material) == item["clean"], "unsafe")
    require(material.keys() <= set(item["materials"]), "materials")
    require(
        isinstance(item["authors"], dict)
        and item["authors"]
        and all(name(a) for a in item["authors"]),
        "authors",
    )
    if "wave" in reasons:
        _wave_inputs(policy, material)
    return item


def _eligible(item, route, reasons):
    require(isinstance(item["providers"], list) and isinstance(item["modes"], list))
    require(
        route["provider"] in item["providers"] and route["mode"] in item["modes"],
        "provider",
    )
    require(
        route["reviewer"].casefold() not in {a.casefold() for a in item["authors"]},
        "author",
    )
    families = {name(f).casefold() for f in item["authors"].values()}
    if reasons & FAMILY:
        require(
            "unknown" not in families
            and route["family"].casefold() not in families | {"unknown"},
            "family",
        )


def _route(policy, route):
    for key in ("provider", "reviewer", "family"):
        name(route[key])
    if route["provider"] == "openrouter.ai":
        from .review_transport import router_savant

        require(router_savant(route), "provider")
    else:
        name(route["model"])
    require(route["provider"] == route["recipient"], "recipient")
    require(route["transport"] == ("https" if policy["live"] else "mock"), "transport")
    require(route["mode"] in ("free", "subscription", "paid"), "price")
    require((units(route["maximum"]) == 0) == (route["mode"] == "free"), "price")


def _send(route, payload):
    if route["transport"] == "mock":
        return {"status": route["result"], "amount": route["actual"]}
    from .review_transport import send

    return send(route, payload)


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


def _attempt(path, root, policy, route, materials, reasons):
    keys = sorted(materials)
    payload = {"reasons": sorted(reasons), "parts": [materials[k] for k in keys]}
    if len(keys) > 1:
        require(bundle(materials) in policy.get("bundles", []), "unsafe_combination")
    versions = {k: policy["parts"][k]["version"] for k in keys}
    provider = {
        k: route[k] for k in ("provider", "model", "family", "reviewer", "transport")
    }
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
    try:
        with transaction(path) as db:
            verify(db)
            budget.start(db, attempt)
    except ERRORS:
        budget.settle(path, attempt, 0, "cancelled")
        raise

    # No write lock while the provider runs. Failures here cannot prove
    # non-delivery. Keep the durable upper bound until reconciliation.
    try:
        reply = _send(route, payload)
        status, amount = reply["status"], units(reply["amount"])
        require(status in {"reviewed", "changes_requested", "partial", "unavailable"})
        budget.settle(path, attempt, amount, status)
    except (*ERRORS, ImportError, RuntimeError):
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


def _execute(root, request, report):
    require(request.keys() == {"project", "reasons", "parts"})
    root = root.resolve(strict=True)
    path = budget.location(request["project"])
    require(not path.resolve().is_relative_to(root), "unsafe_account")
    parts = request["parts"]
    require(isinstance(parts, dict) and parts and isinstance(request["reasons"], list))
    with transaction(path) as db:
        policy = _current(db, request["project"], root)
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
                _route(policy, route)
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
    for eligible, route in sorted(routes, key=lambda pair: -len(pair[0])):
        selected = pending & eligible
        if not selected:
            continue
        try:
            result = _attempt(
                path, root, policy, route, {k: parts[k] for k in selected}, reasons
            )
        except Blocked as error:
            if str(error) == "pending_attempt":
                gaps.append("pending_attempt")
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
        for key in parts.keys() - pending:
            item = policy["parts"][key]
            require(item["version"] == version(root, item["sources"]), "version")

    if complete:
        report.update(status="reviewed", external=policy["live"])
        return
    if not gaps:
        substitute = _internal(policy, parts, reasons, root)
        if substitute:
            report.update(status="internal", internal=substitute)
            return
    gaps.extend(sorted(pending))
    if len(parts) > 1:
        gaps.append("interaction")
    if not issues and not report["attempts"]:
        issues.append({"reason": "no_provider"})


def run(args):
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
