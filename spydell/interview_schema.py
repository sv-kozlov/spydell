"""Shared interview input schema for MCP discovery and display."""

NAME = "show_interview"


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
_IMAGE = _object(["path", "alt"], path={**_text(360), "description": "PNG or JPEG relative to the project root."},
                 alt=_text(240), caption=_text(180))
_CHART = _object(["type", "values"], type={"type": "string", "enum": ["line", "bar"]},
                 values=_array({"type": "number", "minimum": -1e15, "maximum": 1e15}, 120),
                 labels=_array(_text(40), 120), unit=_text(32), caption=_text(180))
# The three levels share a single definition per visual in tools/list.
_DEFINITIONS = dict(diagram=_DIAGRAM, image=_IMAGE, chart=_CHART)
VISUALS = {kind: {"$ref": f"#/$defs/{kind}"} for kind in _DEFINITIONS}
_OPTION = _object(["label"], label=_text(160), detail=_text(360), **VISUALS,
                  recommended={"type": "boolean"})
_QUESTION = _object(["text"], text=_text(480), id=_text(96), number={"type": "integer", "minimum": 1},
                    hint=_text(420), **VISUALS, options=_array(_OPTION, 10, 2),
                    multiple={"type": "boolean", "description": "Allow multiple selections."})
SCHEMA = _object(["title", "questions"], title=_text(120), hint=_text(420), **VISUALS,
                 questions=_array(_QUESTION, 15))
SCHEMA["$defs"] = _DEFINITIONS
