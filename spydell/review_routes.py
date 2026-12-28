"""Approved review routes. A service name never establishes model independence."""

import re
from urllib.parse import urlsplit

from .review_budget import name, require, units

ROUTER = "openrouter.ai"
GO = "opencode.ai"
BASE = {ROUTER: "/api/v1", GO: "/inference/go/openai/v1"}
PATHS = {"chat_completions": "/chat/completions", "responses": "/responses"}
SEGMENT = r"[A-Za-z0-9][A-Za-z0-9._-]{0,126}"
MODEL = re.compile(rf"(?:{SEGMENT}/)?{SEGMENT}(?::free)?")
# The only implicit broker permission in existing policies.
LEGACY = "subquadratic/subq-savant-1.5"


def model_id(value):
    require(isinstance(value, str) and MODEL.fullmatch(value) and ".." not in value, "model")
    require(value.lower().split(":")[0] not in ("openrouter/auto", "auto"), "model")
    return value


def family(value):
    label = name(value).casefold()
    return "subquadratic" if label in ("subq-savant", "savant", "subq") else label


def upstream(route):
    if route["provider"] == ROUTER and "id" not in route:
        return "subquadratic"
    return route.get("upstream")


def validate(route):
    host = name(route["provider"])
    require(route["recipient"] == host, "recipient")
    model = model_id(route["model"])
    require(route.get("allow_fallbacks", False) is False, "provider")
    require(route["mode"] in ("free", "paid", "subscription"), "price")
    require((units(route["maximum"]) == 0) == (route["mode"] == "free"), "price")
    if model.endswith(":free"):
        require(route["mode"] == "free", "price")
    if model.split("/")[-1].casefold().startswith("subq-savant-"):
        require(family(route.get("family", "")) == "subquadratic", "family")
    if "id" not in route:
        require(not route.keys() & {"upstream", "protocol", "via", "trust_gateway", "zero_retention",
                                    "client", "gateway"}, "route")
        require(route.get("transport") != "operator" and host != GO, "route")
        if host == ROUTER:
            require(model == LEGACY and route["mode"] == "paid"
                    and route["api_key_env"] == "OPENROUTER_API_KEY"
                    and route["endpoint"] == "https://openrouter.ai/api/v1/chat/completions", "provider")
        else:
            require(route.get("api_key_env") not in ("OPENROUTER_API_KEY", "OPENCODE_GO_API_KEY"),
                    "provider")
        return
    name(route["id"])
    name(route["client"])
    require(route.get("gateway", host) == host, "recipient")
    via = route.get("via", [])
    require(isinstance(via, list) and all(name(v) for v in via), "recipient")
    require(type(route.get("zero_retention", False)) is bool, "retention")
    if upstream(route) is None:
        require(route.get("trust_gateway") is True and not route.get("zero_retention"), "recipient")
    else:
        name(upstream(route))
        require("trust_gateway" not in route, "recipient")
    if route["transport"] == "operator":
        require(not route.keys() & {"endpoint", "api_key_env", "protocol"}, "transport")
        return
    require(route["transport"] == "https" and route["protocol"] in PATHS, "protocol")
    if host == ROUTER:
        require(route["protocol"] == "chat_completions" and "/" in model
                and upstream(route) and route["mode"] != "subscription"
                and route["api_key_env"] == "OPENROUTER_API_KEY", "provider")
    if host not in BASE:
        require(route["api_key_env"] not in ("OPENROUTER_API_KEY", "OPENCODE_GO_API_KEY"), "key")
    if host == GO:
        require(route["api_key_env"] == "OPENCODE_GO_API_KEY"
                and route.get("third_party") is True, "provider")
        if route["mode"] == "subscription":
            require(1 <= units(route.get("allowance_factor", 1)) <= 100, "price")
            require((route.get("balance_disabled") is True) != (route.get("allow_balance") is True),
                    "balance_policy")
    if route["mode"] == "subscription":
        require(route.get("metered") is True, "price")


def endpoint(route):
    validate(route)
    url = urlsplit(route["endpoint"])
    host = route["provider"]
    protocol = route.get("protocol", "chat_completions")
    require(url.hostname == host and route["endpoint"] == "https://" + host + url.path
            and re.fullmatch(r"[a-z0-9.-]+", host) and ".." not in host
            and re.fullmatch(r"/(?:[A-Za-z0-9_.-]+/)*" + PATHS[protocol][1:], url.path)
            and not set(url.path.split("/")) & {".", ".."}, "endpoint")
    if host in BASE:
        require(url.path == BASE[host] + PATHS[protocol], "endpoint")
    require(re.fullmatch(r"[A-Z][A-Z0-9_]*_API_KEY", route["api_key_env"]), "key")
    require(0 < units(route["max_tokens"]) <= 65536, "tokens")
    for field in ("input_per_million", "output_per_million"):
        require((units(route[field]) == 0) == (route["mode"] == "free"), "price")
    return url
