"""Public catalogues and separate account checks. No review materials on GET."""

import http.client
import os
import ssl
from decimal import Decimal
from pathlib import Path

from .formats import decode_json
from .review_budget import Blocked, require
from .review_routes import GO, ROUTER, BASE, MODEL, endpoint, family, model_id, upstream

SERVICES = {"openrouter": ROUTER, "opencode-go": GO}


def connection(host):
    bundle = os.environ.get("SSL_CERT_FILE")
    context = ssl.create_default_context(cafile=bundle or None)
    if not bundle and not context.get_ca_certs():
        if Path("/etc/ssl/cert.pem").is_file():
            context.load_verify_locations("/etc/ssl/cert.pem")
        else:
            import certifi
            context.load_verify_locations(certifi.where())
    return http.client.HTTPSConnection(host, timeout=60, context=context)


def _get(host, path, key=None):
    conn = connection(host)
    try:
        if key is None:
            conn.request("GET", path)
        else:
            require((host == ROUTER and path in ("/api/v1/key", "/api/v1/models/user"))
                    or (host == GO and path == "/inference/go/v1/usage"), "provider")
            conn.request("GET", path, headers={"Authorization": "Bearer " + key})
        response = conn.getresponse()
        if key and response.status in (401, 403):
            raise Blocked("authorization_denied")
        require(response.status == 200, "catalog")
        raw = response.read(8_388_609)
        require(len(raw) <= 8_388_608, "catalog")
        return decode_json(raw, parse_float=Decimal)["usage" if path == "/inference/go/v1/usage" else "data"]
    finally:
        conn.close()


def _router_models(key):
    require(key and key.isascii() and key.isprintable() and " " not in key, "key")
    require(isinstance(_get(ROUTER, "/api/v1/key", key), dict), "authorization_unknown")
    return _get(ROUTER, "/api/v1/models/user", key)


def account_access(key, model):
    require(any(m["id"] == model for m in _router_models(key)),
            "account_model_unavailable")


def go_access(key):
    require(key and key.isascii() and key.isprintable() and " " not in key, "key")
    meters = _get(GO, "/inference/go/v1/usage", key)
    for period in ("rolling", "weekly", "monthly"):
        meter = meters[period]
        require(meter["status"] == "ok" and type(meter["percent"]) is int
                and 0 <= meter["percent"] < 100, "subscription_unavailable")


def catalog(host, model=None):
    require(host in BASE, "provider")
    path = "/api/v1/models" if host == ROUTER else "/inference/go/v1/models"
    if model is not None:
        require(host == ROUTER, "provider")
        path += "/" + model_id(model) + "/endpoints"
    return _get(host, path)


def inspect_account(provider):
    """Explicit CLI-only check. No project data or model generation."""
    require(provider in SERVICES, "provider")
    host = SERVICES[provider]
    key = os.environ.get("OPENROUTER_API_KEY" if host == ROUTER else "OPENCODE_GO_API_KEY")
    result = dict(provider=provider, status="unchecked", models=[], generation=None)
    if not key or not key.strip():
        return dict(result, status="missing_key")
    try:
        if host == ROUTER:
            rows = _router_models(key)
            source = "account"
        else:
            go_access(key)
            rows = catalog(host)
            source = "public"
        require(isinstance(rows, list), "catalog")
        models = sorted({row["id"] for row in rows if isinstance(row, dict)
                         and isinstance(row.get("id"), str) and MODEL.fullmatch(row["id"])
                         and row.get("status") in (None, "active", "beta")})
        return dict(result, status="ok", source=source, models=models)
    except Blocked as error:
        return dict(result, status=str(error))
    except (OSError, http.client.HTTPException, ImportError):
        return dict(result, status="connection")
    except (KeyError, ValueError, TypeError, RecursionError):
        return dict(result, status="invalid_catalog")


def _price(value):
    require(type(value) in (str, Decimal, int), "price")
    price = Decimal(value)
    require(price.is_finite() and 0 <= price <= 10**6, "price")
    return price


def preflight(route):
    """Return the public receipt label where the gateway can pin a supplier."""
    host, model = route["provider"], route["model"]
    if host not in BASE:
        return upstream(route)
    if host == ROUTER:
        listing = catalog(host, model)
        require(listing["id"] == model, "model")
        matches = [e for e in listing["endpoints"] if e["tag"] == upstream(route)
                   and e["model_id"] == model and e["status"] == 0]
        require(len(matches) == 1, "provider")
        entry = matches[0]
        label = entry["provider_name"]
        require(isinstance(label, str) and label.strip(), "provider")
        prices = entry["pricing"]
        require(not any(_price(prices.get(k, 0)) for k in ("request", "internal_reasoning")), "price")
        rates = [_price(prices[k]) * 10**12 for k in ("prompt", "completion")]
    else:
        matches = [m for m in catalog(host) if m["id"] == model]
        require(len(matches) == 1, "model")
        entry = matches[0]
        require(entry.get("status") in (None, "active", "beta"), "model")
        api = entry["api"].get(route["protocol"].replace("_", "-"))
        require(api and api["base_url"] == "https://" + host + BASE[host], "protocol")
        if entry.get("family"):
            require(family(entry["family"]) == family(route["family"]), "family")
        if route.get("zero_retention"):
            require(entry["go"].get("zdr") is True, "retention")
        prices = entry["cost"]["text"]
        rates = [_price(prices[k]["price"]) * 10**6 for k in ("input", "output")]
        label = upstream(route)
    require(rates == [route["input_per_million"], route["output_per_million"]], "price")
    return label


def inspect_route(route, auth=False):
    result = dict(reachable=None, key_present=None, authorized=None, listed=None,
                  account_access=None, price_match=None, protocol=None, generation=None)
    try:
        endpoint(route)
        result["key_present"] = bool(os.environ.get(route["api_key_env"]))
        result["protocol"] = route.get("protocol", "chat_completions")
        if route["provider"] not in BASE:
            return result
        preflight(route)
        result.update(reachable=True, listed=True, price_match=True)
        if auth:
            key = os.environ.get(route["api_key_env"])
            if route["provider"] == GO:
                go_access(key)
                result.update(authorized=True, subscription_available=True)
            else:
                account_access(key, route["model"])
                result.update(authorized=True, account_access=True)
    except (OSError, http.client.HTTPException, ImportError):
        result.update(reachable=False, error="connection")
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError) as exc:
        error = str(exc) if isinstance(exc, Blocked) else "invalid_catalog_or_route"
        result.update(error=error)
        if error in ("authorization_denied", "account_model_unavailable"):
            result.update(reachable=True)
        if error == "subscription_unavailable":
            result.update(authorized=True, subscription_available=False)
        if error == "authorization_denied":
            result.update(authorized=False)
        if error == "account_model_unavailable":
            result.update(authorized=True, account_access=False)
        if error == "price":
            result.update(price_match=False)
        if error == "model":
            result.update(listed=False)
    return result
