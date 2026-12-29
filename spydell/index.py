"""Read-only, per-checkout context. Only parsed source material survives a request."""

import os
import re
from collections import Counter, defaultdict, deque
from pathlib import Path

from . import links, origins
from .contracts import is_contract, structured_source_allowed
from .state import identifier
from .document_paths import allowed, safe

RULES = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "CONTRIBUTING.md",
    "openspec/config.yaml",
    "openspec/config.yml",
}
ARCHIVE = {"archive", "archives", "архив", "history"}
CONTRACTS = {".yaml", ".yml", ".json", ".proto"}
EVIDENCE_FILES = {".json", ".jsonl", ".yaml", ".yml", ".toml", ".csv", ".log", ".proto"}
MAX_EVIDENCE_BYTES = 1_000_000
DATA = {".jsonl", ".json", ".yaml", ".yml"}
CODE = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".go",
    ".java",
    ".cpp",
    ".c",
    ".h",
    ".rs",
    ".rb",
    ".php",
    ".swift",
    ".kt",
    ".cs",
    ".vue",
    ".sh",
    ".sql",
    ".toml",
    ".arch",
    ".css",
    ".html",
}
DESIGN = re.compile(
    r"(?:^|[/._-])(cjm|ux|ui|design|scenarios?|components?|tokens?|screens?|макеты|сценарии)(?:[/._-]|$)",
    re.IGNORECASE,
)
CONDITION = re.compile(
    r"\b(must|shall|never|нельзя|запрещ\w*|обязател\w*|не допуска\w*|ограничени\w*|совместим\w*)\b",
    re.IGNORECASE,
)


def historical(path):
    return not ARCHIVE.isdisjoint(Path(path.casefold()).parts)


def kind(path):
    if historical(path):
        return "history"
    if path in RULES or Path(path).name == "AGENTS.md":
        return "rule"
    if Path(path).suffix.lower() in DATA and not path.endswith("/.openspec.yaml"):
        return "data"
    if Path(path).suffix.lower() in CODE:
        return (
            "test"
            if re.search(r"(^|[/._-])tests?[/._-]", path, re.IGNORECASE)
            else "code"
        )
    if path.startswith("openspec/specs/"):
        return "spec"
    if path.startswith("openspec/changes/"):
        return "change"
    if Path(path).name == "map.md":
        return "decision"
    return "design" if DESIGN.search(path) else "doc"


def terms(text):
    return {word for word in re.findall(r"\w+", text.casefold()) if len(word) > 2}


class Index:
    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Нужен каталог проекта")
        self._cache = {}

    def rules(self):
        return {
            name: data[0] for name, data in self._cache.items() if kind(name) == "rule"
        }

    def search(
        self,
        question: str,
        *,
        change: str | None = None,
        history: bool = False,
        paths: list[str] | None = None,
        full: bool = False,
        defer_evidence: bool = False,
        lookup: bool = False,
    ) -> dict:
        if change is not None:
            identifier(change)
        if full and defer_evidence:
            raise ValueError("При полном чтении свидетельства не откладываются")
        if self.root.resolve(strict=True) != self.root:
            raise ValueError("Изменился корень проекта")
        query = _Query(self, change, history, defer_evidence=defer_evidence)
        if lookup and (change or full or not paths or len(paths) != 1
                       or not paths[0].endswith("/map.md") or not origins.CODE.fullmatch(question)):
            raise ValueError("lookup требует один путь к карте и точный код решения без change")
        result = query.search(question, paths, full, lookup=lookup)
        if lookup:
            result["notes"].append("Поиск по адресу. Обратные ссылки не проверялись.")
        self._cache = query.documents
        return result


class _Query:
    def __init__(self, index, change, history, defer_evidence=False):
        self.root = index.root
        self.prefix = f"openspec/changes/{change}/" if change else ""
        self.history = history
        self.cache = index._cache
        self.documents = {}
        self.evidence_documents = {}
        self.ids = defaultdict(list)
        self.references = defaultdict(list)
        self.proposal_maps = {}
        self.issues = []
        self.notes = set()
        self.contracts = set()
        self.hits = {}
        self.queue = deque()
        self.expanded = set()
        self.defer_evidence = defer_evidence
        self.deferred_evidence = []
        self.contract_link_types = defaultdict(set)

    def files(self):
        def error(exc):
            self.issues.append(f"Не удалось просмотреть каталог {exc.filename}")

        for folder, dirs, names in os.walk(self.root, onerror=error):
            parent = Path(folder).relative_to(self.root)
            if parent.parts and ".git" in dirs + names:
                dirs.clear()
                continue
            dirs[:] = sorted(
                d
                for d in dirs
                if allowed(d)
                and (
                    parent.parts
                    or d in {"openspec", "docs", ".spydell", "skills"}
                    or DESIGN.search(d)
                )
                and (parent != Path("openspec") or d in {"specs", "changes"})
                and (self.history or d.casefold() not in ARCHIVE)
            )
            for name in sorted(names):
                path = str(parent / name)
                if not allowed(name):
                    continue
                if (
                    path in RULES
                    or (
                        name.endswith(".md")
                        and (
                            path.startswith(
                                (
                                    "openspec/specs/",
                                    "openspec/changes/",
                                    "skills/spydell",
                                )
                            )
                            or ".spydell" in parent.parts
                            or DESIGN.search(path)
                            or name in {"AGENTS.md", "map.md"}
                        )
                    )
                    or self.prefix
                    and path == self.prefix + ".openspec.yaml"
                ):
                    yield path

    def safe(self, path):
        return safe(self.root, path)

    def read(self, path, anchor="", source="", raw_evidence=False):
        path = str(Path(path))

        if (
            self.prefix
            and path.startswith("openspec/changes/")
            and not historical(path)
            and not path.startswith(self.prefix)
        ):
            if source:
                self.issues.append(f"{source} — другое изменение {path}")
            return []
        ext = Path(path).suffix.lower()
        data = ext in DATA and path not in RULES and not path.endswith("/.openspec.yaml")
        try:
            if data and ext in CONTRACTS and not structured_source_allowed(Path(path)):
                raise ValueError
            if raw_evidence and ext in EVIDENCE_FILES:
                if path not in self.evidence_documents:
                    if not self.safe(path) or (self.root / path).stat().st_size > MAX_EVIDENCE_BYTES:
                        raise ValueError
                    text = (self.root / path).read_text(encoding="utf-8")
                    self.evidence_documents[path] = (text, [links.Fragment(path, 1, text)])
                text, parts = self.evidence_documents[path]
                result = links.address(path, text, parts, anchor)
                if not result:
                    self.issues.append(f"{source} — пустой или неоднозначный адрес {path}#{anchor}")
                return result
            if path not in self.documents:
                if not self.safe(path):
                    raise ValueError
                if ext in DATA | {".toml", ".arch"} and (self.root / path).stat().st_size > MAX_EVIDENCE_BYTES:
                    raise ValueError
                if ext == ".proto":
                    self.contracts.add(path)
                    return []
                if ext not in CODE | DATA | {".md", ".txt"}:
                    raise ValueError
                text = (self.root / path).read_text(encoding="utf-8")
                if path in self.cache and self.cache[path][0] == text:
                    parts = self.cache[path][1]
                elif ext in CODE or data:
                    if ext in CONTRACTS:
                        try:
                            if is_contract(Path(path), text):
                                self.contracts.add(path)
                                return []
                        except ValueError:
                            self.issues.append(f"{source} — некорректный формат {path}")
                            return []
                    parts = [links.Fragment(path, 1, text)]
                else:
                    parts = list(links.parse(path, text))
                self.documents[path] = text, parts
            text, parts = self.documents[path]
            result = links.address(path, text, parts, anchor)
            if not result:
                self.issues.append(
                    f"{source} — пустой или неоднозначный адрес {path}#{anchor}"
                )
            return result
        except (OSError, ValueError):
            self.issues.append(
                f"{source} — источник недоступен или вне области чтения {path}"
            )
            return []

    def add(self, part, basis, required=True, link_type=None):
        key = (part.path, part.line)
        existing = self.hits.get(key)
        if existing:
            if required and not self.hits[key]["required"]:
                self.hits[key].update(required=True, basis=basis)
            if link_type:
                types = self.hits[key].setdefault("link_types", [])
                if link_type not in types:
                    types.append(link_type)
                    types.sort()
            # A wider range can start on the same line. Its remaining text
            # and nested links must survive a previous, shorter selection.
            if len(existing["text"]) >= len(part.text):
                return
            required = existing["required"]
        category = kind(part.path)
        self.hits[key] = {
            "path": part.path,
            "line": part.line,
            "text": part.text,
            "kind": category,
            "basis": basis,
            "required": required
            or category == "rule"
            or bool(CONDITION.search(part.text)),
        }
        if category == "decision" and (fields := links.decision_fields(part)):
            self.hits[key]["decision"] = fields
        if existing and "link_types" in existing:
            self.hits[key]["link_types"] = existing["link_types"]
        elif link_type:
            self.hits[key]["link_types"] = [link_type]
        if category in {"code", "test"}:
            self.notes.add(
                "Проверены только указанные фрагменты рабочей копии. Полнота охвата и результат запуска тестов не установлены."
            )
        elif category == "data":
            self.notes.add("Данные прочитаны как текст; их содержание и результаты не проверены.")
        elif category != "history" and not (
            link_type == "evid" and Path(part.path).suffix.lower() in EVIDENCE_FILES
        ):
            self.queue.append(part)

    def follow(self, part, *, direct=True):
        for ref in links.occurrences(part.text):
            label, target = ref.label, ref.target
            origin = f"{part.path}:{part.line + ref.line - 1}"
            link_type = None if ref.relation == "reference" else ref.relation
            if link_type == "evidence_for":
                link_type = "evid"
            if link_type in ("nav", "related_to"):
                self.notes.add(
                    "Навигационные ссылки доступны в исходных фрагментах; "
                    "для чтения цели укажите её явно."
                )
                continue
            # Keep the originating claim together with its local conditions,
            # including the address of any evidence that was deferred.
            if (part.path, part.line) in self.hits and (link_type or not re.match(r"^\w+:", target)):
                self.hits[part.path, part.line]["required"] = True
            if link_type == "evid" and self.defer_evidence:
                if re.match(r"^\w+:", target):
                    address = "внешний источник"
                else:
                    file, separator, anchor = target.partition("#")
                    path = links.target(part.path, file)
                    address = (
                        "недоступный путь"
                        if Path(path).is_absolute() or ".." in Path(path).parts
                        else path + (separator + anchor if separator else "")
                    )
                self.deferred_evidence.append({
                    "source": origin,
                    "target": address,
                })
                continue
            if link_type == "evid":
                self.notes.add(
                    "Ссылка на свидетельство не подтверждает проверку; "
                    "сверьте содержание, версию и результат."
                )
            if re.match(r"^\w+:", target):
                if "figma." in target or re.search("экран|макет", label, re.IGNORECASE):
                    self.layout(origin, target)
                if link_type:
                    self.issues.append(f"{origin} — внешний типизированный источник не прочитан")
                continue
            file, _, anchor = target.partition("#")
            path = links.target(part.path, file)
            if Path(path).suffix in {".pen", ".fig", ".sketch", ".png", ".jpg"}:
                self.layout(origin, target)
                if not self.safe(path):
                    self.issues.append(f"{origin} — макет недоступен {path}")
                elif link_type in {"rule", "req", "evid"}:
                    self.issues.append(f"{origin} — содержимое источника {path} не прочитано")
                continue
            # A reference in a linked document is not a new search root.
            # Keep addressed UI chains and explicit mandatory instructions.
            if (not direct and not link_type and not CONDITION.search(ref.context)
                    and not (anchor and kind(path) == "design")):
                self.notes.add("Вложенные обычные ссылки остаются в тексте. Для чтения укажите --path.")
                continue
            ids = links.label_ids(label)
            strict = link_type in {"rule", "req"} and path.lower().endswith(".md")
            if strict and not ids and (links.NUMBER.search(label) or links.DECISION.search(label)):
                # Check the label even if this file has already been read in full.
                self.issues.append(f"{origin} — неоднозначный набор номеров в ссылке на {path}")
            key = (path, anchor, tuple(sorted(ids)), "/" in label, link_type)
            if key in self.expanded:
                continue
            before = len(self.issues)
            if link_type == "evid" and Path(path).suffix.lower() in EVIDENCE_FILES:
                found = self.read(path, anchor, origin, raw_evidence=True)
            else:
                found = self.read(path, anchor, origin)
            if link_type and path in self.contracts:
                self.contract_link_types[path].add(link_type)
            # A link to a numbered object names that object within the document.
            if ids and found:
                counts = Counter(code for f in found for code in links.fragment_ids(f))
                unresolved = [code for code in ids if not counts[code] or (strict and counts[code] > 1)]
                if not unresolved:
                    found = links.labelled_sections(found, ids)
                elif (strict or (len(unresolved) < len(ids) and "/" not in label)
                      or links.CODE_RANGE.search(label) or links.DECISION_RANGE.search(label)):
                    # Preserve the source when a named object is missing or ambiguous.
                    self.issues.append(
                        f"{origin} — не удалось однозначно выделить объекты {', '.join(unresolved)} в {path}"
                    )
            for related in found:
                self.add(related, f"Ссылка из {origin}", link_type=link_type)
            if len(self.issues) == before and (found or path in self.contracts):
                self.expanded.add(key)
        schema_template = part.path.startswith("openspec/schemas/") and "/templates/" in part.path
        if part.path.endswith("/tasks.md") and part.ids and not schema_template:
            # Follow explicit addresses only. The CLI graph owns readiness and
            # validates malformed, cyclic and legacy sequential lists separately.
            from .task_metadata import dependencies, graph_description
            description, errors = graph_description(part.text)
            fields = dependencies(description)
            if errors or len(fields) > 1 or (fields and fields[0][2] is None):
                self.issues.append(f"{part.path}:{part.line} — проверьте поле Depends on")
            elif fields:
                for number in fields[0][2]:
                    self.resolve(
                        number,
                        f"{part.path}:{part.line}",
                        [p for p in self.documents[part.path][1] if number in p.ids],
                    )

    def layout(self, origin, target):
        self.notes.add("Известна ссылка на макет. Внешний вид не проверен.")
        if not re.search(r"(#|node-id=)\S+", target):
            self.issues.append(f"{origin} — нет идентификатора экрана {target}")

    def resolve(self, code, origin, targets):
        if len(targets) != 1:
            self.issues.append(f"{origin} — не найден однозначный адрес {code}")
        for target in targets:
            self.add(
                target,
                f"Код {code} из {origin}"
                if len(targets) == 1
                else f"Возможный адрес {code}",
                len(targets) == 1,
            )

        if len(targets) == 1 and kind(targets[0].path) == "decision":
            self._resolution_chain(targets[0])

    def _resolution_chain(self, part):
        seen = set()
        while True:
            key = (part.path, part.line)
            seen.add(key)
            code = self.hits[key].get("decision", {}).get("resolved_by")
            if not code:
                return
            matches = [p for p in self.documents[part.path][1] if code in p.ids]
            if len(matches) != 1:
                self.issues.append(f"{part.path}:{part.line} — нет однозначного решения {code}")
                return
            target = matches[0]
            if (target.path, target.line) in seen:
                self.issues.append(f"{part.path}:{part.line} — цикл решений {code}")
                return
            self.add(target, f"resolved_by {part.path}:{part.line}")
            part = target

    def package(self):
        base = self.root / self.prefix
        if not base.is_dir() or base.resolve() != base:
            self.issues.append("Нет доступного каталога пакета")
            return

        def error(exc):
            self.issues.append(f"Не удалось прочитать пакет: {exc.filename}")

        for folder, dirs, files in base.walk(on_error=error):
            for name in sorted(dirs.copy()):
                sub = folder / name
                if not allowed(name) or (sub / ".git").exists():
                    dirs.remove(name)
                    self.issues.append(f"Пропущен каталог {sub.relative_to(base)}")
            dirs.sort()
            for name in sorted(files):
                f = folder / name
                path = str(f.relative_to(self.root))
                try:
                    if not self.safe(
                        path
                    ) or f.suffix.lower() not in CODE | CONTRACTS | {
                        ".md",
                        ".txt",
                        ".toml",
                        ".csv",
                        ".rst",
                    }:
                        self.issues.append(f"Пропущен файл {path}")
                        continue
                    text = f.read_text(encoding="utf-8")
                    self.add(links.Fragment(path, 1, text), "Полный пакет")
                except (ValueError, OSError):
                    self.issues.append(f"Не удалось прочитать {path}")
        self.queue.clear()

    def _scope(self, prefix):
        if prefix not in self.proposal_maps:
            self.proposal_maps[prefix] = origins.MapScope(
                prefix, self.documents.get(prefix + "proposal.md", ("",))[0],
                self.documents.get(prefix + "acceptance/spec-matrix.md", ("",))[0])
        return self.proposal_maps[prefix]

    def _decision_targets(self, part, code, *, reverse=False):
        maps = set(origins._maps(part.path, part.text, code))
        if not maps and kind(part.path) == "change":
            prefix = "/".join(part.path.split("/")[:3]) + "/"
            maps = self._scope(prefix).candidates(part.path, part.text, code)
            # A bare code in a change requirement can be looked up directly.
            # It cannot establish ownership in reverse on a partial checkout.
            if (
                not maps and not reverse and code.startswith("R")
                and part.heading.lower().startswith("requirement:")
                and code in links.decisions(links.LINK.sub(" ", part.text))
            ):
                return self.ids[code]
        if len(maps) != 1:
            return []
        return [item for item in self.ids[code] if item.path in maps]

    def search(self, question, paths, full, *, lookup=False):
        fragments = []
        # Literal path queries need global rules, but no global object index.
        # Numbered references still resolve against the entire permitted scope.
        addressed = paths and not full and not self.prefix and not re.search(r"\d", question)
        for path in self.files():
            if (addressed or lookup) and kind(path) != "rule":
                continue
            fragments.extend(self.read(path))
        if self.prefix and not any(p.startswith(self.prefix) for p in self.documents):
            self.issues.append(f"Не найден пакет {self.prefix}")
        # A proposal identifies its initiative. A design may also cite unrelated
        # maps as historical examples and cannot narrow the scope by itself.
        if self.prefix:
            scope = self._scope(self.prefix)
            maps = scope.default | set(origins._maps(scope.table, scope.intro))
            if maps:
                fragments = [
                    f for f in fragments if kind(f.path) != "decision" or f.path in maps
                ]
        for part in fragments:
            for code in part.ids:
                self.ids[code].append(part)
            if part.heading.lower().startswith("requirement:"):
                for code in set(links.decisions(part.text)):
                    self.references[code].append(part)
        if full and self.prefix:
            self.package()
        else:
            if paths:
                fragments = []
                for address in paths:
                    path, _, anchor = address.partition("#")
                    fragments.extend(self.read(path, anchor, "Запрос"))
            self.select(question, fragments, paths)
        roots = set(self.queue)
        while self.queue:
            part = self.queue.popleft()
            self.follow(part, direct=part in roots)
        if self.deferred_evidence:
            self.issues.append(
                "Свидетельства отложены. Для проверки повторите с --include-evidence."
            )
        if not self.hits and not self.contracts:
            self.issues.append(
                "Нет совпадений в выбранных источниках. Полнота не подтверждена."
            )
        result = {
            "hits": list(self.hits.values()),
            "issues": list(dict.fromkeys(self.issues)),
            "contracts": sorted(self.contracts),
            "notes": sorted(self.notes),
        }
        if self.deferred_evidence:
            result["deferred_evidence"] = self.deferred_evidence
        if self.contract_link_types:
            result["contract_link_types"] = {
                path: sorted(types) for path, types in self.contract_link_types.items()
            }
        return result

    def select(self, question, fragments, paths):
        codes = links.decisions(question) or [
            code
            for code in links.NUMBER.findall(question.upper())
            if code in self.ids
            or (
                code == question.strip().upper()
                and (code[0].isdigit() or re.fullmatch(r"[A-Z]\d+", code))
            )
        ]
        if question.strip() in self.ids:
            codes = [question.strip()]
        if codes:
            for code in codes:
                matches = [f for f in fragments if code in f.ids]
                self.resolve(code, "Запрос", matches)
                if len(matches) == 1:
                    part = matches[0]
                    if kind(part.path) == "decision":
                        for key in part.ids:
                            for target in self.references[key]:
                                if self._decision_targets(target, key, reverse=True) == [part]:
                                    self.add(
                                        target,
                                        f"Основание {key} из {part.path}:{part.line}",
                                    )
                    elif part.heading:
                        for key in dict.fromkeys(links.decisions(part.text)):
                            self.resolve(key, part.path, self._decision_targets(part, key))
            return
        words = terms(question)
        scored = []
        for part in fragments:
            if paths and (not question or kind(part.path) in {"code", "test"}):
                basis = "Адрес из запроса"
                if question and kind(part.path) == "test":
                    basis = (
                        "Возможная связь по совпадению имени или текста. Покрытие не подтверждено."
                        if question.casefold()
                        in (part.path + " " + part.text).casefold()
                        else "Указанный тест. Связь со сценарием не подтверждена."
                    )
                self.add(part, basis, False)
                continue
            score = len(words & terms(part.text))
            if question and question.casefold() in part.text.casefold():
                score += len(words) + 1
            if score:
                scored.append((score, part))
        threshold = min(len(words), max((score for score, _ in scored), default=0))
        for score, part in sorted(scored, key=lambda item: -item[0]):
            if score >= threshold:
                self.add(part, "Совпадение текста. Связь требует проверки.", False)
