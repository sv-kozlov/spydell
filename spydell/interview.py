"""One read-only MCP Apps view. Content belongs to the invocation, never to the resource."""

from functools import lru_cache
import hashlib
import json
from pathlib import Path

from mcp import types as t
from mcp.server.lowlevel.helper_types import ReadResourceContents

NAME = "show_interview"
MIME = "text/html;profile=mcp-app"


def _text(limit):
    return {"type": "string", "maxLength": limit, "pattern": r"\S"}


def _array(items, maximum, minimum=1):
    return {"type": "array", "items": items, "minItems": minimum, "maxItems": maximum}


def _object(required, **properties):
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


_NODE = _text(64)
_LINK = _object(["from", "to"], **{"from": _NODE, "to": _NODE, "label": _text(80)})
_DIAGRAM = {
    **_object([], caption=_text(180),
              steps=_array({"oneOf": [_NODE, _array(_NODE, 4, 2)]}, 8, 2),
              links=_array(_LINK, 10)),
    "oneOf": [{"required": ["steps"]}, {"required": ["links"]}],
    "description": "Use steps for a sequence, with nested arrays for simultaneous actions, or links for directed relationships.",
}
_OPTION = _object(["label"], label=_text(160), detail=_text(360), diagram=_DIAGRAM,
                  recommended={"type": "boolean"})
_QUESTION = _object(["text"], text=_text(480), id=_text(96), number={"type": "integer", "minimum": 1},
                    hint=_text(420), diagram=_DIAGRAM, options=_array(_OPTION, 10, 2),
                    multiple={"type": "boolean", "description": "Allow multiple selections."})
SCHEMA = _object(["title", "questions"], title=_text(120), hint=_text(420), diagram=_DIAGRAM,
                 questions=_array(_QUESTION, 15))


@lru_cache(maxsize=1)
def view():
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    digest = hashlib.sha256(html.encode()).hexdigest()[:16]
    return "ui://spydell/questions-" + digest + ".html", html


def tool():
    return t.Tool(
        name=NAME, title="Spydell interview",
        description="Use native questions by default. Only call this tool for an essential diagram that native "
                    "questions and images in chat cannot convey. Supply a diagram on the group, a question or "
                    "an option. Use only question numbers from the map. Wait for the confirmed result.",
        inputSchema=SCHEMA,
        annotations=t.ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
        _meta={"ui": {"resourceUri": view()[0]}, "openai/ui": {"preferredModelDisplayMode": "inline"}},
    )


def resource():
    return t.Resource(uri=view()[0], name="Spydell interview", mimeType=MIME)


def read(uri):
    expected, html = view()
    if str(uri) != expected:
        raise ValueError("Неизвестный ресурс интервью")
    display = {"availableDisplayModes": ["inline"], "preferredDisplayMode": "inline"}
    return [ReadResourceContents(html, MIME, meta={"ui": display, "openai/ui": display})]


def _unique(values, field):
    keys = [str(value).strip().casefold() for value in values]
    if len(set(keys)) != len(keys):
        raise ValueError(f"Повторяется {field}")


def _illustration(item):
    diagram = item.get("diagram", {})
    lines = [diagram["caption"]] if "caption" in diagram else []
    if "steps" in diagram:
        def stage(step):
            return step if isinstance(step, str) else "(одновременно: " + " + ".join(step) + ")"
        lines.append(" → ".join(stage(step) for step in diagram["steps"]))
    for edge in diagram.get("links", []):
        label = " — " + edge["label"] if "label" in edge else ""
        lines.append(edge["from"] + label + " → " + edge["to"])
    return lines


def show(data):
    """The MCP server validates SCHEMA before dispatch. Check cross-field invariants here."""
    if len(json.dumps(data, ensure_ascii=False).encode()) > 24000:
        raise ValueError("Разделите блок на несколько карточек до 24 000 байт каждая")
    questions = data["questions"]
    if "diagram" not in data and not any(
        "diagram" in q or any("diagram" in opt for opt in q.get("options", []))
        for q in questions
    ):
        raise ValueError("Для вопросов без схемы используйте стандартную форму клиента или чат.")
    for field in ("number", "id"):
        _unique((q[field] for q in questions if field in q), field)
    _unique(((q.get("id"), q.get("number"), q["text"]) for q in questions), "вопрос")
    lines = [data["title"], data.get("hint"), *_illustration(data)]
    for q in questions:
        options = q.get("options", [])
        if not options and q.get("multiple"):
            raise ValueError("Для multiple нужны варианты ответа")
        _unique((opt["label"] for opt in options), "вариант ответа")
        prefix = f"№{q['number']} " if "number" in q else ""
        lines.extend(["", prefix + q["text"], q.get("hint"), *_illustration(q)])
        if q.get("multiple"):
            lines.append("Можно выбрать несколько вариантов.")
        for opt in options:
            recommendation = " (рекомендация)" if opt.get("recommended") else ""
            lines.extend(["• " + opt["label"] + recommendation, opt.get("detail"), *_illustration(opt)])
    lines.append("Можно ответить своими словами или отложить вопрос.")
    return t.CallToolResult(content=[t.TextContent(type="text", text="\n".join(s for s in lines if s is not None))],
                            structuredContent={"interview": data})
