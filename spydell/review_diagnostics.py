"""Read-only public discovery and local policy checks. No review dispatch."""

import http.client
import os
import sys
import time

from . import agents, review_budget as budget
from .formats import decode_json
from .review import PROBE, binding, clean, ERRORS, _current, _permission, _route, _selected_route
from .review_budget import Blocked, require
from .review_catalog import SERVICES, catalog, inspect_route
from .review_routes import MODEL, endpoint


ROUTE_FIELDS = {
    "id", "client", "transport", "protocol", "provider", "recipient", "upstream",
    "via", "endpoint", "api_key_env", "model", "family", "reviewer", "mode", "maximum",
    "max_tokens", "input_per_million", "output_per_million", "zero_retention",
    "trust_gateway", "third_party", "metered", "allow_fallbacks", "balance_disabled",
    "allow_balance", "allowance_factor",
}


def probe_draft(root, project, route, machine="local"):
    """Build a disabled, one-route policy. No credentials, source files or database writes."""
    require(isinstance(route, dict) and route.keys() <= ROUTE_FIELDS, "route")
    route = budget.route_defaults(route)
    route.setdefault("max_tokens", 1024)
    require(route.get("id") and route["transport"] == "https", "route")
    endpoint(route)
    now = int(time.time())
    maximum = route["maximum"]
    modes = [route["mode"]]
    if route.get("allow_balance") is True:
        modes.append("paid")
    part = dict(enabled=True, anonymous=True, sufficient=True, version=budget.digest(PROBE),
                clean=clean(PROBE), authors={"operator": "unknown"}, providers=[route["provider"]],
                routes=[route["id"]], modes=modes, materials=["description"],
                allowed_reasons=["risk"], reasons=[])
    policy = dict(project=budget.name(project), roots=[binding(root)], purpose="review",
                  revision=1, enabled=False, live=True, probe_only=True, period="probe",
                  start=now, end=now + 3600, limits={"project": {"total": maximum,
                  "shares": {budget.name(machine): maximum}}}, parts={"probe": part}, routes=[route])
    _route(policy, route)
    return policy


def diagnose(args):
    command = args["request"]
    result = dict(operation=command, generation=None, authorized=None, account_access=None)
    try:
        if args.get("auth"):
            require(command == "doctor" and args.get("route") and args.get("project"), "route")
        if command == "configure":
            require(args.get("project") and not args.get("route") and not args.get("provider"), "project")
            raw = sys.stdin.read(65537)
            require(len(raw) <= 65536, "route")
            return dict(result, draft=probe_draft(args["root"], args["project"], decode_json(raw)),
                        synthetic=PROBE)
        if command == "providers":
            return dict(result, catalogs=SERVICES, transports=["https", "operator"])
        if command == "models":
            require(args.get("provider") in SERVICES, "provider")
            entries = catalog(SERVICES[args["provider"]])
            return dict(result, reachable=True, models=sorted(
                item["id"] for item in entries if MODEL.fullmatch(item["id"])))
        root = args["root"]
        result["review"] = agents.decision(root, "review")["status"]
        if not args.get("project"):
            require(not args.get("route"), "project")
            if command == "doctor":
                result["keys_present"] = {key: bool(os.environ.get(key))
                                          for key in ("OPENROUTER_API_KEY", "OPENCODE_GO_API_KEY")}
            return result
        with budget.transaction(budget.location(args["project"])) as db:
            policy = _current(db, args["project"], root)
            _permission(policy)
            result.update(revision=policy["revision"], live=policy["live"],
                          available=budget.available(db, policy["period"], "project"))
        rows = result["routes"] = []
        for route in policy["routes"]:
            if args.get("route") and args["route"] != route.get("id"):
                continue
            _route(policy, route)
            row = {k: route[k] for k in ("id", "transport", "provider", "model", "mode", "maximum")
                   if k in route}
            rows.append(row)
            if command == "doctor":
                _selected_route(root, route)
                if args.get("auth"):
                    require(route["transport"] == "https" and route["provider"] in SERVICES.values(),
                            "auth_unsupported")
                if route["transport"] == "https":
                    row.update(inspect_route(route, args.get("auth", False)))
        require(rows, "route")
        return result
    except Blocked as error:
        return dict(result, error=str(error))
    except (*ERRORS, ArithmeticError, ImportError, http.client.HTTPException):
        return dict(result, error="catalog_or_account_unavailable")
