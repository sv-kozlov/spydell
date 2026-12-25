"""Render Markdown with source positions. Only generated markup reaches the document view."""

import re
from html import escape

from markdown_it import MarkdownIt

from .links import slug, target

ANCHOR = re.compile(r'<a\s+(?:id|name)=["\']([\w.-]+)["\']\s*></a>')
RESOURCE = re.compile(r"<!--\s*spydell:resource:[^>]*-->")
CHECKBOX = re.compile(r"^\[([ xX])\]\s+")


def render(text, source="", documents=()):
    md = MarkdownIt("commonmark", {"html": False, "maxNesting": 40}).enable(["table", "strikethrough"])
    tokens = md.parse(text)
    anchors = {}
    item = None
    for pos, token in enumerate(tokens):
        if token.map and token.nesting == 1:
            token.attrSet("data-line", str(token.map[0] + 1))
        if token.type == "list_item_open":
            item = token
        if token.type != "inline":
            continue
        line = token.map[0] + 1 if token.map else None
        if tokens[pos - 1].type == "heading_open":
            name = slug("".join(c.content for c in token.children if c.type in ("text", "code_inline")))
            anchors.setdefault(name, line)
        for child in token.children:
            if child.type == "link_open":
                child.attrSet("data-target", child.attrs.pop("href"))
            elif child.type == "image":
                # Only expose an inert reference to an enumerated local diagram.
                path = target(source, child.attrs.pop("src"))
                label = child.content or "Изображение"
                if path in documents and path.endswith((".svg", ".png", ".mmd", ".mermaid")):
                    child.type = "html_inline"
                    child.content = f'<span data-image="{escape(path, quote=True)}">{escape(label)}</span>'
                else:
                    child.type = "text"
                    child.content = label
            elif child.type == "text":
                for anchor in ANCHOR.findall(child.content):
                    anchors.setdefault(anchor, line)
                child.content = RESOURCE.sub("", ANCHOR.sub("", child.content))
        if item is not None and token.children and token.children[0].type == "text":
            first = token.children[0]
            if match := CHECKBOX.match(first.content):
                first.content = first.content[match.end():]
                item.attrSet("class", "check done" if match[1].lower() == "x" else "check")
        item = None
    return {"html": md.renderer.render(tokens, md.options, {}), "anchors": anchors}
