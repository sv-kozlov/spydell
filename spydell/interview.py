"""One read-only MCP Apps view. Content belongs to the invocation, never to the resource."""

import base64
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import stat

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
_IMAGE = _object(["path", "alt"], path={**_text(360), "description": "PNG or JPEG relative to the project root."},
                 alt=_text(240), caption=_text(180))
_CHART = _object(["type", "values"], type={"type": "string", "enum": ["line", "bar"]},
                 values=_array({"type": "number", "minimum": -1e15, "maximum": 1e15}, 120),
                 labels=_array(_text(40), 120), unit=_text(32), caption=_text(180))
_VISUALS = dict(diagram=_DIAGRAM, image=_IMAGE, chart=_CHART)
_OPTION = _object(["label"], label=_text(160), detail=_text(360), **_VISUALS,
                  recommended={"type": "boolean"})
_QUESTION = _object(["text"], text=_text(480), id=_text(96), number={"type": "integer", "minimum": 1},
                    hint=_text(420), **_VISUALS, options=_array(_OPTION, 10, 2),
                    multiple={"type": "boolean", "description": "Allow multiple selections."})
SCHEMA = _object(["title", "questions"], title=_text(120), hint=_text(420), **_VISUALS,
                 questions=_array(_QUESTION, 15))


@lru_cache(maxsize=1)
def view():
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    digest = hashlib.sha256(html.encode()).hexdigest()[:16]
    return "ui://spydell/questions-" + digest + ".html", html


def tool():
    return t.Tool(
        name=NAME, title="Spydell interview",
        description="Use native questions by default. Only call for essential inline visuals that native questions "
                    "cannot convey. Add one image, chart or diagram per group, question or option. "
                    "Use one label per chart value. Use only question numbers from the map. Wait for confirmation.",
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
    if "image" in item:
        image = item["image"]
        return [image.get("caption"), "Изображение — " + image["alt"]]
    if "chart" in item:
        chart = item["chart"]
        values = chart["values"]
        labels = chart.get("labels", range(1, len(values) + 1))
        if len(labels) != len(values) or not all(math.isfinite(v) for v in values):
            raise ValueError("Для каждой числовой точки нужна одна подпись либо опустите labels")
        if chart["type"] == "line" and len(values) < 2:
            raise ValueError("Для линейного графика нужны хотя бы две точки")
        name = "График" if chart["type"] == "line" else "Столбчатая диаграмма"
        unit = f" ({chart['unit']})" if "unit" in chart else ""
        return [chart.get("caption"), name + unit + " — " + ", ".join(
            f"{k}: {v}" for k, v in zip(labels, values, strict=True))]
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


def _images(project, paths):
    """Keep local image bytes in the per-call UI metadata, outside the model's text."""
    if not paths:
        return None
    from . import mcp_access
    from .migration import _directory

    policy = mcp_access.load(project) if project else None
    if not policy or policy.restricted:
        raise ValueError("Чтение изображений проекта ограничено")
    remaining = 4 * 1024 * 1024
    result = {}
    for name in paths:
        path = Path(name)
        if path.is_absolute() or any(p.startswith(".") for p in path.parts) or "\\" in name or ":" in name:
            raise ValueError("Укажите относительный путь к изображению внутри проекта")
        ext = path.suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg"):
            raise ValueError("Для карточки нужны изображения PNG или JPEG")
        try:
            with _directory(project.root / path.parent) as directory:
                def opener(filename, flags):
                    return os.open(filename, flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)

                with open(path.name, "rb", opener=opener) as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        raise ValueError("Нужен обычный файл изображения без ссылок")
                    raw = stream.read(remaining + 1)
        except OSError as exc:
            raise ValueError("Не удалось открыть изображение проекта") from exc
        remaining -= len(raw)
        if remaining < 0:
            raise ValueError("Размер изображений в карточке превышает 4 МиБ")
        if (ext == ".png" and raw.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                and raw.endswith(b"IEND\xae\x42\x60\x82")):
            mime = "image/png"
        elif ext != ".png" and raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"):
            mime = "image/jpeg"
        else:
            raise ValueError("Формат изображения не соответствует расширению файла")
        result[name] = f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
    if mcp_access.load(project).version != policy.version:
        raise ValueError("Права на чтение изображений изменились")
    return {"spydell/images": result}


def show(data, project=None):
    """The MCP server validates SCHEMA before dispatch. Check cross-field invariants here."""
    if len(json.dumps(data, ensure_ascii=False).encode()) > 24000:
        raise ValueError("Разделите блок на несколько карточек до 24 000 байт каждая")
    questions = data["questions"]
    items = [data, *questions, *(opt for q in questions for opt in q.get("options", []))]
    visuals = [item.keys() & _VISUALS.keys() for item in items]
    if not any(visuals):
        raise ValueError("Для вопросов без графики используйте стандартную форму клиента или чат.")
    if any(len(keys) > 1 for keys in visuals):
        raise ValueError("В каждом блоке, вопросе или варианте выберите одну иллюстрацию")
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
    paths = dict.fromkeys(item["image"]["path"] for item in items if "image" in item)
    return t.CallToolResult(content=[t.TextContent(type="text", text="\n".join(s for s in lines if s is not None))],
                            structuredContent={"interview": data}, _meta=_images(project, paths))
