"""Workflow help for MCP links and confirmed Codex turns.

The supervisor names the step, never a delivery address. Each managed thread
selects locally and confirms only its own completed turn. For a different
recipient start a separate thread. Explicit catalog results are independent
of past deliveries, even when automatic suggestions are suppressed.
"""

from .formats import decode_json
from .mcp_catalog import REGISTRY
from .mcp_discovery import STEPS, discover, row

_META = "spydell/hints"


def step_for(action, step=None):
    if step is not None:
        target = f"{action}.{step}"
        if not isinstance(step, str) or target not in STEPS:
            raise ValueError(f"invalid_arguments: ask source=catalog stage={action or ''}")
        return target
    matches = [name for name in STEPS if name.split(".")[0] == action]
    if len(matches) == 1:
        return matches[0]
    return action if matches else None


def attach(result, target, policy, delivery=None, *, blocked=None, restore=False, assignment=None):
    """Use blocked=False for success or the one relevant key for an obstacle."""
    if not target or blocked is False:
        return result
    if target not in STEPS or delivery is None or delivery.reason:
        linked = dict(result, catalog=f"catalog:{target}")
        if delivery and delivery.reason == "history_unavailable":
            linked["hint_issue"] = delivery.reason
        return linked
    available = {}
    for key in STEPS[target]:
        if blocked is not None and key != blocked:
            continue
        if assignment and key == "summary" and not assignment.get("build"):
            continue
        hint = row(key, policy.allowed)
        if assignment and key in ("action", "matrix", "report", "summary", "coverage", "dependencies", "readiness"):
            fields = REGISTRY[key].schema["properties"]
            args = {k: assignment[k] for k in ("change", "task", "build", "action")
                    if k in fields and assignment.get(k)}
            if key == "action" and args.get("action") != "implement":
                args.pop("task", None)
            if not policy.allowed(key, args):
                continue
            hint["arguments"] = args
        # No suite/environment grant can be inferred from a step alone.
        if not hint.get("restricted") and "requires" not in hint:
            available[key] = hint
    if restore:
        keys = tuple(available)[:3]
        delivery.page((k, REGISTRY[k].version) for k in keys)
    else:
        keys = delivery.select(available, limit=1 if blocked else 3)
    return dict(result, hints=[available[k] for k in keys]) if keys else result


def metadata(key, result):
    """Only the descriptions present in this response, never the step inventory."""
    if not isinstance(result, dict):
        return {}
    if key == "catalog":
        rows = result.get("items", [result])
    elif key in ("handoff", "readiness"):
        rows = result.get("hints", [])
    else:
        return {}
    pairs = [[k, REGISTRY[k].version] for item in rows if (k := item.get("operation")) in REGISTRY]
    return {_META: pairs} if pairs else {}


def receive_page(delivery, item, policy):
    """Consume only a completed app-server tool event from the current thread/turn."""
    if (
        item.get("type") != "mcpToolCall"
        or item.get("server") != "spydell"
        or item.get("tool") != "ask"
        or item.get("status") != "completed"
        or item.get("error")
    ):
        return
    args = item.get("arguments")
    result = item.get("result")
    if (
        not isinstance(args, dict)
        or args.get("source") != "catalog"
        or not isinstance(result, dict)
    ):
        return
    meta = result.get("_meta")
    if not isinstance(meta, dict) or not meta.get(_META) or not result.get("content"):
        return
    try:
        scope = [policy.version,meta["spydell/page"]] if "spydell/page" in meta else policy.version
        page = discover(args, policy.allowed, scope)
        (content,) = result["content"]
        if content.get("type") != "text" or decode_json(content.get("text")) != page:
            return
        if metadata("catalog", page).get(_META) == meta[_META]:
            delivery.add_page(meta[_META])
    except (ValueError, TypeError, AttributeError, RecursionError):
        # Missing or stale transport evidence must not acknowledge a different page.
        return
