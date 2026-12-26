"""Read-only, per-query structural search of HTTP and Protobuf contracts."""

import os
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import yaml

from . import proto
from .formats import decode_json

_HTTP = {".json", ".yaml", ".yml"}
_API_NAME = re.compile(
    r"(^|[_.-])(openapi\d*|swagger\d*|api|consumers)($|[_.-])", re.IGNORECASE
)
_SKIP = {"vendor", "node_modules", "__pycache__", "build", "dist", "venv"}
_SECRET = re.compile(
    r"(?:secret|credential|password|private[-_]?key|api[-_]?key|^\.?env\b|^(?:tokens?|keys?|auth|access|login|config)(?:[_.-]|$))",
    re.IGNORECASE,
)
_METHODS = {"get", "put", "post", "patch", "delete", "head", "options", "trace"}


def _history(path):
    return any(s.lower() in {"archive", "archives", "history"} for s in path.parts)


def _allowed(path):
    return all(
        part not in _SKIP
        and (not part.startswith(".") or part == ".spydell")
        and not _SECRET.search(part)
        for part in path.parts
    )


class _Map(dict):
    """The original source line of each key is retained even for JSON flow maps."""


def _load(text):
    # Read scalar values literally, including version numbers and YAML 1.1 words like "on".
    def convert(node):
        if id(node) in seen:
            raise ValueError("YAML alias")
        seen.add(id(node))
        if isinstance(node, yaml.ScalarNode):
            return node.value
        if isinstance(node, yaml.SequenceNode):
            return [convert(v) for v in node.value]
        result = _Map()
        result.lines = {}
        result.line = node.start_mark.line + 1
        for key, value in node.value:
            if (
                not isinstance(key, yaml.ScalarNode)
                or key.value in result
                or key.value == "<<"
            ):
                raise ValueError("ambiguous key")
            result.lines[key.value] = key.start_mark.line + 1
            result[key.value] = convert(value)
        return result

    seen = set()
    root = yaml.compose(text, Loader=yaml.BaseLoader)
    if not isinstance(root, yaml.MappingNode):
        raise TypeError("expected object")
    return convert(root)


def structured_source_allowed(path):
    return _allowed(path) or path == Path("openspec/config.example.yaml")


def is_contract(path, text):
    """Classify a bounded, explicitly linked document before expanding its contents."""
    try:
        if path.suffix.lower() == ".json":
            doc = decode_json(text)
        else:
            doc = _load(text)
    except (yaml.YAMLError, TypeError, RecursionError) as error:
        raise ValueError("invalid structured source") from error
    if not isinstance(doc, (dict, list)):
        raise ValueError("expected an object or array")
    if isinstance(doc, dict) and (
        {"openapi", "swagger", "$ref"} & doc.keys() or isinstance(doc.get("consumers"), list)
    ):
        return True
    if any(part.casefold() == "artifacts" for part in path.parts[:-1]):
        return False
    if _API_NAME.search(path.stem):
        return True
    # "paths" and "components" also occur in ordinary plans and build reports.
    return isinstance(doc, dict) and any(
        isinstance(doc.get(k), dict) for k in ("paths", "components", "definitions")
    )


def _closure(seeds, edges):
    seen = set(seeds)
    queue = list(seen)
    while queue:
        for target in edges.get(queue.pop(), ()):
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return seen


class Contracts:
    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)

    def search(
        self,
        question: str,
        *,
        change: str | None = None,
        history: bool = False,
        paths: list[str] | None = None,
    ) -> dict:
        index = _Index(self.root, change, history, paths or [])
        index.build()
        return index.answer(question)


class _Index:
    def __init__(self, root, change, history, paths):
        self.root = root
        self.change = change
        self.history = history
        self.explicit = {Path(p) for p in paths}
        self.documents = {}
        self.protos = {}
        self.nodes = {}
        self.edges = defaultdict(set)
        self.reverse = defaultdict(set)
        self.aliases = defaultdict(set)
        self.gaps = defaultdict(list)
        self.registries = []

    def eligible(self, path):
        if not _allowed(path) or path.is_absolute():
            return False
        if _history(path):
            return self.history or path in self.explicit
        if (
            self.change
            and path.parts[:2] == ("openspec", "changes")
            and len(path.parts) >= 3
        ):
            return path.parts[2] == self.change
        return True

    def files(self):
        def error(exc):
            self.gaps[None].append(
                f"Недоступен каталог контрактов ({type(exc).__name__})"
            )

        paths = set(self.explicit)
        for folder, dirs, files in self.root.walk(on_error=error):
            relative = folder.relative_to(self.root)
            dirs[:] = [
                d
                for d in dirs
                if d.casefold() != "artifacts"
                and self.eligible(relative / d)
                and not (folder / d).is_symlink()
                and not (folder / d / ".git").exists()
            ]
            for name in files:
                path = relative / name
                if not self.eligible(path):
                    continue
                if path.suffix == ".proto" or (
                    path.suffix in _HTTP
                    and _API_NAME.search(path.stem)
                ):
                    paths.add(path)
        return sorted(paths)

    def read(self, path):
        if path.suffix not in _HTTP | {".proto"} or not self.eligible(path):
            raise ValueError
        file = self.root / path
        for parent in (*reversed(path.parents), path):
            entry = self.root / parent
            if entry.is_symlink() or (
                parent != Path(".") and parent != path and (entry / ".git").exists()
            ):
                raise ValueError
        if (
            not file.is_file()
            or file.stat().st_nlink != 1
            or file.resolve(strict=True) != file
        ):
            raise ValueError
        return file.read_text(encoding="utf-8")

    def document(self, path):
        if path not in self.documents:
            self.documents[path] = _load(self.read(path))
        return self.documents[path]

    def build(self):
        for path in self.files():
            try:
                if path.suffix == ".proto":
                    self.protos[path] = proto.parse(self.read(path))
                    continue
                doc = self.document(path)
                if "openapi" in doc or "swagger" in doc:
                    self.http(path, doc)
                elif "consumers" in doc:
                    self.registries.append((path, doc["consumers"]))
                elif path in self.explicit:
                    self.gaps[path].append(f"{path}: не найдено описание контракта")
            except (
                OSError,
                ValueError,
                yaml.YAMLError,
                RecursionError,
                TypeError,
                AttributeError,
            ):
                self.gaps[path].append(
                    f"{path}: контракт недоступен или разобран не полностью"
                )
        self.protobuf()
        for path, consumers in self.registries:
            self.consumers(path, consumers)

    def add(self, key, path, line, kind, name, version, **attrs):
        self.nodes[key] = dict(
            path=str(path),
            line=line,
            kind="contract",
            required=True,
            name=name,
            element=kind,
            version=version,
            history=_history(path),
            **attrs,
        )
        self.aliases[key].add(name)
        if kind != "operation":
            self.aliases[key].add(name.split(".")[-1])

    def link(self, source, target):
        self.edges[source].add(target)
        self.reverse[target].add(source)

    def http(self, path, doc):
        version = str(doc.get("info", {}).get("version", ""))
        for base, schemas in [
            (("definitions",), doc.get("definitions", {})),
            (("components", "schemas"), doc.get("components", {}).get("schemas", {})),
        ]:
            for name, schema in schemas.items():
                self.schema(
                    path, (*base, name), schema, version, name, schemas.lines[name]
                )
        for route, item in doc.get("paths", {}).items():
            if "$ref" in item:
                self.gaps[path].append(
                    f"{path}:{item.line}: путь {route} задан через $ref, разбор неполный"
                )
            for verb, operation in item.items():
                if verb.lower() not in _METHODS:
                    continue
                name = verb.upper() + " " + route
                key = (path, ("paths", route, verb), version)
                self.add(key, path, item.lines[verb], "operation", name, version)
                if isinstance(operation.get("operationId"), str):
                    self.aliases[key].add(operation["operationId"])
                if "x-consumers" in operation:
                    self.consumers(path, operation["x-consumers"], key)
                for section in ("parameters", "responses", "requestBody"):
                    if section in operation:
                        self.walk(
                            key,
                            path,
                            (*key[1], section),
                            operation[section],
                            version,
                            name,
                        )
                if "parameters" in item:
                    self.walk(
                        key,
                        path,
                        ("paths", route, "parameters"),
                        item["parameters"],
                        version,
                        name,
                    )

    def schema(self, path, pointer, value, version, name, line, kind="schema"):
        key = (path, pointer, version)
        if key not in self.nodes:
            self.add(key, path, line, kind, name, version, type=value.get("type", ""))
            self.walk(key, path, pointer, value, version, name)
        return key

    def walk(self, parent, path, pointer, value, version, name):
        if isinstance(value, list):
            for i, child in enumerate(value):
                self.walk(parent, path, (*pointer, str(i)), child, version, name)
        if not isinstance(value, dict):
            return
        if "$ref" in value:
            ref = value["$ref"]
            try:
                filename, _, fragment = ref.partition("#")
                if filename.startswith("/") or ":" in filename or "?" in filename:
                    raise ValueError
                source = (
                    Path(os.path.normpath(path.parent / unquote(filename)))
                    if filename
                    else path
                )
                if source.suffix not in _HTTP or _history(path) != _history(source):
                    raise ValueError
                target = self.document(source)
                parts = unquote(fragment).split("/")
                if parts[0]:
                    raise ValueError
                address = tuple(
                    p.replace("~1", "/").replace("~0", "~") for p in parts[1:]
                )
                line = target.line
                for part in address:
                    line = target.lines[part]
                    target = target[part]
                label = address[-1] if address else source.stem
                self.link(
                    parent, self.schema(source, address, target, version, label, line)
                )
            except (
                OSError,
                KeyError,
                ValueError,
                yaml.YAMLError,
                AttributeError,
                TypeError,
                RecursionError,
            ):
                self.gaps[parent].append(
                    f"{path}:{value.lines['$ref']}: не разрешена ссылка $ref {ref}"
                )
        for key, child in value.items():
            pos = (*pointer, key)
            if key == "properties":
                for field, schema in child.items():
                    target = self.schema(
                        path,
                        (*pos, field),
                        schema,
                        version,
                        name + "." + field,
                        child.lines[field],
                        "field",
                    )
                    self.link(parent, target)
            elif key not in {
                "example",
                "examples",
                "default",
                "enum",
                "description",
            } and not key.startswith("x-"):
                self.walk(parent, path, pos, child, version, name)

    def protobuf(self):
        imports = defaultdict(set)
        public = defaultdict(set)
        types = set()
        for path, file in self.protos.items():
            for line in file.gaps:
                self.gaps[path].append(f"{path}:{line}: неполный разбор Protobuf")
            for ref, line, exported in file.imports:
                matches = {path.parent / ref, Path(ref)} & self.protos.keys()
                matches = {p for p in matches if _history(p) == _history(path)}
                if len(matches) != 1:
                    self.gaps[path].append(
                        f"{path}:{line}: не разрешён однозначно импорт {ref}"
                    )
                    continue
                imports[path].update(matches)
                if exported:
                    public[path].update(matches)
            version = next(
                (
                    p
                    for p in reversed(file.package.split("."))
                    if re.fullmatch(r"v\d+\w*", p)
                ),
                "",
            )
            for decl in file.declarations:
                key = (path, decl.name)
                if key in self.nodes:
                    self.gaps[path].append(
                        f"{path}:{decl.line}: повтор имени {decl.name}"
                    )
                    continue
                self.add(
                    key,
                    path,
                    decl.line,
                    decl.kind,
                    decl.name,
                    version,
                    package=file.package,
                    number=decl.number,
                    types=list(decl.types),
                )
                if decl.kind in {"message", "enum"}:
                    types.add(key)
                if decl.kind in {"rpc", "field"}:
                    self.link((path, decl.owner), key)
                if decl.number is not None:
                    self.aliases[key].add(f"{decl.owner}#{decl.number}")
                if decl.kind == "rpc":
                    self.aliases[key].add(f"/{decl.owner}/{decl.name.split('.')[-1]}")
        for path, file in self.protos.items():
            visible = {path} | _closure(imports[path], public)
            for decl in file.declarations:
                source = (path, decl.name)
                for ref in decl.types:
                    if ref in proto.SCALARS:
                        continue
                    scope = "" if ref.startswith(".") else decl.owner
                    while True:
                        name = (scope + "." + ref).strip(".")
                        matches = {(p, name) for p in visible} & types
                        if matches or not scope:
                            break
                        scope = scope.rpartition(".")[0]
                    if len(matches) == 1:
                        self.link(source, matches.pop())
                    else:
                        self.gaps[source].append(
                            f"{path}:{decl.line}: не разрешён однозначно тип {ref} для {decl.name}"
                        )

    def consumers(self, path, entries, operation=None):
        if not isinstance(entries, list):
            self.gaps[path].append(f"{path}: не удалось разобрать список потребителей")
            return
        for index, entry in enumerate(entries):
            if isinstance(entry, str) and operation:
                entry = {"name": entry}
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                self.gaps[path].append(
                    f"{path}: пропущено имя потребителя №{index + 1}"
                )
                continue
            name = entry["name"]
            version = str(entry.get("version", ""))
            if version.lower() in {"~", "null"}:
                version = ""
            targets = (
                [operation]
                if operation
                else [
                    key
                    for key, node in self.nodes.items()
                    if node["element"] in {"operation", "rpc"}
                    and node["history"] == _history(path)
                    and isinstance(entry.get("operation"), str)
                    and entry["operation"] in self.aliases[key]
                    and (
                        node["element"] != "rpc"
                        or entry["operation"] == node["name"]
                        or entry["operation"].startswith("/")
                    )
                    and ("path" not in entry or entry["path"] == node["path"])
                ]
            )
            if version:
                matches = [
                    key
                    for key in targets
                    if self.nodes[key]["version"] in ("", version)
                ]
            else:
                matches = targets
            if len(matches) != 1:
                issue = f"{path}: для {name} не определена однозначно операция {entry.get('operation', '')} версии {version}"
                for key in targets or [path]:
                    self.gaps[key].append(issue)
                continue
            target = matches[0]
            if not version:
                self.gaps[target].append(
                    f"{path}: для потребителя {name} не указана версия контракта"
                )
            elif not self.nodes[target]["version"]:
                self.gaps[target].append(
                    f"{path}: у {name} не подтверждена версия контракта {version}"
                )
            key = (path, target, index)
            line = getattr(entry, "line", self.nodes[target]["line"])
            self.add(key, path, line, "consumer", name, version)
            self.link(key, target)

    def answer(self, question):
        # Resolve explicit object names before short aliases; never assume that siblings
        # of a shared dependency are affected by a change to an individual field.
        candidates = set()
        for key, aliases in self.aliases.items():
            if any(
                alias
                and re.search(
                    r"(?<![\w.#/])" + re.escape(alias) + r"(?![\w#/]|\.\w)", question
                )
                for alias in aliases
            ):
                candidates.add(key)
        versions = set(re.findall(r"(?<![\w./])v\d+(?:\.\d+)*(?!\w|\.\w)", question))
        versions.update(
            re.findall(
                r"(?:верси\w*|version)\s+(\d+(?:\.\d+)*)(?!\w|\.\w)",
                question,
                re.IGNORECASE,
            )
        )
        issues = []
        notes = []
        if versions and candidates:
            candidates = {
                key for key in candidates if self.nodes[key]["version"] in versions
            }
            if not candidates:
                issues.append(
                    "Не найдена версия контракта " + ", ".join(sorted(versions))
                )
        if len(candidates) > 1:
            issues.append(
                "Неоднозначная цель. Уточните полное имя, источник и версию контракта."
            )
            selected = candidates
        else:
            selected = _closure(candidates, self.edges) | _closure(
                candidates, self.reverse
            )
        sources = {key[0] for key in selected} | self.explicit
        for path in sorted(self.explicit - {key[0] for key in selected}):
            if not self.gaps.get(path):
                issues.append(f"{path}: не найден запрошенный элемент контракта")
        if selected:
            notes.append(
                "Показаны только зарегистрированные связи. Полнота списка потребителей и совместимость не проверены."
            )
        for source, problems in self.gaps.items():
            if source in sources or source in selected:
                issues.extend(problems)
            elif source is None or isinstance(source, Path):
                notes.extend(problems)
        hits = []
        for key in selected:
            node = self.nodes[key]
            name = node["name"]
            links = sorted(
                self.nodes[other]["name"] for other in self.edges[key] & selected
            )
            uses = sorted(
                self.nodes[other]["name"] for other in self.reverse[key] & selected
            )
            text = node["element"] + " " + name
            if node.get("number") is not None:
                text += f" = {node['number']}"
            if node.get("types"):
                text += " (" + ", ".join(node["types"]) + ")"
            if node["version"]:
                text += " · " + node["version"]
            if links:
                text += " → " + ", ".join(links)
            hits.append(
                dict(
                    node,
                    text=text,
                    dependencies=links,
                    used_by=uses,
                    match=key in candidates,
                )
            )
        hits.sort(
            key=lambda hit: (
                not hit["match"],
                hit["path"],
                hit["line"],
                hit["name"],
                hit["version"],
            )
        )
        return {
            "hits": hits,
            "issues": sorted(set(issues)),
            "notes": sorted(set(notes)),
        }
