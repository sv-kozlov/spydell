"""Strict project-local document inputs, independent of plan and workflows."""

import math
from pathlib import Path
import yaml
from ..formats import decode_json


def local(root, name):
    path = root / name
    if (
        Path(name).is_absolute()
        or not path.resolve().is_relative_to(root)
        or path.resolve() != path
    ):
        raise ValueError(f"invalid_path: {name}")
    return path


class Document(yaml.SafeLoader):
    def compose_node(self, parent, index):
        event = self.peek_event()
        if event.anchor or getattr(event, "tag", None):
            raise ValueError("anchors, aliases and tags are not allowed")
        self.depth = getattr(self, "depth", 0) + 1
        if self.depth > 40:
            raise ValueError("YAML depth")
        node = super().compose_node(parent, index)
        self.depth -= 1
        return node

    def construct_mapping(self, node, deep=False):
        result = {}
        for k, v in node.value:
            key = self.construct_object(k)
            if not isinstance(key, str) or key in result or key == "<<":
                raise ValueError(f"invalid or duplicate key {key}")
            result[key] = self.construct_object(v)
        return result

    def construct_scalar(self, node):
        value = super().construct_scalar(node)
        tag = node.tag.split(":")[-1]
        if tag in ("int", "float", "bool"):
            raw = decode_json(value)
            if isinstance(raw, float) and not math.isfinite(raw):
                raise ValueError("nonfinite")
        elif tag != "str":
            raise ValueError(f"ambiguous scalar {value}")
        return value


def read_yaml(path, schema):
    try:
        if path.stat().st_size > 4_000_000:
            raise ValueError("size limit")
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=Document)
    except (ValueError, yaml.YAMLError, OverflowError) as exc:
        raise ValueError(f"{path}: invalid YAML: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != schema:
        raise ValueError(f"{path}: unknown schema")
    return data
