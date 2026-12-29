"""Portable event records. No clocks, commits or author names determine precedence."""

from datetime import datetime, timezone
from graphlib import CycleError, TopologicalSorter
from pathlib import PurePosixPath
import re
from uuid import uuid4

import yaml

from .domain import RELATIONS, SCENARIO
from .document_paths import allowed

FORMAT = "spydell.event/v1"
UUID = r"EVT-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
SLUG = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}"
PATH = re.compile(rf"docs/\.spydell/({SLUG})/history/({UUID})\.yaml")
LINKS = ("supersedes", "invalidates", "related_to")
assert set(LINKS) <= set(RELATIONS)
KINDS = ("decision", "implementation", "verification", "discovery", "rollback", "correction", "resolution")
MAX_BYTES = 32768


def new_id():
    return "EVT-" + str(uuid4())


def valid(value, pattern=SLUG):
    if not isinstance(value, str) or not re.fullmatch(pattern, value) or not allowed(value):
        raise ValueError("Недопустимый идентификатор или область события")
    return value


def location(event):
    return f'docs/.spydell/{event["initiative"]}/history/{event["id"]}.yaml'


def _ref(ref):
    if not isinstance(ref, dict) or set(ref) - {"kind", "id", "change", "initiative", "repo", "source"}:
        raise ValueError("Недопустимая ссылка события")
    kind = ref.get("kind")
    if kind not in ("change", "task", "decision", "scenario", "check", "requirement"):
        raise ValueError("Укажите вид ссылки события")
    scope = "initiative" if kind == "decision" else "change"
    if ({"initiative", "change"} & ref.keys()) != {scope}:
        raise ValueError("Для ссылки нужна одна подходящая область")
    valid(ref[scope])
    patterns = {"task": r"\d+(?:\.\d+)*", "decision": r"R\d+_Q\d+", "scenario": SCENARIO.pattern}
    valid(ref.get("id"), patterns.get(kind, SLUG))
    if kind == "change" and ref["change"] != ref["id"]:
        raise ValueError("Имя пакета расходится с областью")
    if "repo" in ref:
        valid(ref["repo"])
    if "source" in ref:
        path = ref["source"]
        if (not isinstance(path, str) or not path or len(path) > 400 or ":" in path or "\\" in path
                or any(not c.isprintable() for c in path)
                or PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts
                or not all(allowed(p) for p in PurePosixPath(path).parts)):
            raise ValueError("Нужен относительный адрес источника")


def validate(item):
    required = {"format", "id", "initiative", "kind", "occurred_at", "summary", "refs"}
    if (not isinstance(item, dict) or not required <= item.keys()
            or item.keys() - required - {"slice", "reason", "target", *LINKS}
            or item["format"] != FORMAT or item["kind"] not in KINDS):
        raise ValueError("Неверные поля события")
    valid(item["id"], UUID)
    valid(item["initiative"])
    if "slice" in item:
        valid(item["slice"])
    timestamp = item["occurred_at"]
    if not isinstance(timestamp, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", timestamp):
        raise ValueError("Нужна дата UTC с суффиксом Z")
    datetime.fromisoformat(timestamp)
    for field in ("summary", "reason"):
        if field in item:
            text = item[field]
            if (not isinstance(text, str) or not text.strip() or len(text) > 500 or not text.isprintable()
                    or re.search(r"(?:^|[\s(])(?:/|~/|[a-zA-Z]:[\\/])", text)):
                raise ValueError("Нужен краткий текст без локальных путей")
    if not isinstance(item["refs"], list) or not 1 <= len(item["refs"]) <= 64:
        raise ValueError("Укажите от 1 до 64 предметных ссылок")
    for ref in item["refs"]:
        _ref(ref)
    if (item["kind"] in ("rollback", "correction")) != ("target" in item):
        raise ValueError("Поле target нужно для rollback и correction")
    if "target" in item:
        valid(item["target"], UUID)
    for key in LINKS:
        values = item.get(key, [])
        if not isinstance(values, list) or len(values) > 64:
            raise ValueError("Нужен список ID событий")
        for value in values:
            valid(value, UUID)
        if item["id"] in values or len(set(values)) != len(values):
            raise ValueError("Повторная ссылка или ссылка на себя")
    if item.get("target") == item["id"]:
        raise ValueError("Ссылка на себя")
    if item["kind"] == "resolution" and len(item.get("supersedes", [])) < 2:
        raise ValueError("Укажите обе альтернативы в supersedes")
    return item


def prepare(fields):
    if not isinstance(fields, dict):
        raise ValueError("Нужна запись события")
    return validate({"format": FORMAT, "id": new_id(),
                     "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **fields})


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError("Ссылки YAML в журнале запрещены")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("Повтор ключа YAML")
        return result


def decode(path, data):
    if len(data) > MAX_BYTES:
        raise ValueError("Событие слишком велико")
    try:
        item = validate(yaml.load(data, Loader=_Loader))
    except (yaml.YAMLError, RecursionError, TypeError) as error:
        raise ValueError("Неверный YAML события") from error
    if location(item) != path:
        raise ValueError("Путь и ID события расходятся")
    return item


def encode(item):
    text = yaml.safe_dump(validate(item), allow_unicode=True, sort_keys=True, width=120)
    decode(location(item), text.encode())
    return text


def issues(records):
    errors, graph = [], {}
    claims = {}
    resolutions = []
    for key, row in records.items():
        parents = set(row.get("supersedes", []) + row.get("invalidates", []))
        if "target" in row:
            parents.add(row["target"])
        graph[key] = parents
        for parent in parents | set(row.get("related_to", [])):
            if parent not in records:
                errors.append(dict(code="missing_target", id=key, target=parent))
        for parent in parents:
            claims.setdefault(parent, set()).add(key)
        if row["kind"] == "resolution":
            resolutions.append(set(row["supersedes"]))
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as error:
        errors.append(dict(code="cycle", ids=error.args[1]))
    for parent, alternatives in claims.items():
        if len(alternatives) > 1 and not any(alternatives <= group for group in resolutions):
            errors.append(dict(code="competing_changes", target=parent, ids=sorted(alternatives)))
    return sorted(errors, key=str)
