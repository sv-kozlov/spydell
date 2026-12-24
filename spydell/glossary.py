"""Exact, scoped vocabulary for OpenSpec prose. Never rewrite a source."""
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

from . import trace
from .links import LINK
from .document_paths import safe

GUIDE = "skills/spydell/references/language.md"
MAP = "GLOSSARY-MAP.md"
NAME = "GLOSSARY.md"


@dataclass(frozen=True)
class Entry:
    term: str
    definition: str
    source: str
    forms: tuple
    aliases: tuple
    level: int

    def summary(self):
        return dict(term=self.term, definition=self.definition, source=self.source)


def _key(text):
    return " ".join(text.casefold().split())


def _variants(value):
    return tuple(part.strip() for part in value.split(",") if part.strip() not in ("", "-", "—"))


def _entries(path, name, issues, level):
    current = None
    content = []
    fields = {}
    count = 0

    def finish():
        term, source = current
        if not content:
            issues.append(f"{source} — нет определения «{term}»")
            return
        yield Entry(term, " ".join(content), source, fields.get("forms", ()), fields.get("avoid", ()), level)

    legacy = path.name == "CONTEXT.md"
    active = not legacy
    for line, text in trace._lines(path):
        if legacy and text.startswith("## "):
            active = text.casefold() in ("## language", "## глоссарий")
        if not active and not current:
            continue
        source = f"{name}:{line}"
        match = re.fullmatch(r"\*\*([^*]+)\*\*:\s*(.*)", text)
        bad_title = re.fullmatch(r"\*\*[^*]*\*\*\s*:?", text)
        if current and (match or bad_title or not text or text.startswith("#")):
            yield from finish()
            current = None
        if match and match[1].strip():
            count += 1
            current = match[1].strip(), source
            content = [match[2]] if match[2] else []
            fields = {}
        elif bad_title or (text.startswith("**") and not current):
            issues.append(f"{source} — ожидается **Term**:")
        elif field := re.fullmatch(r"_([^_]+)_:\s*(.*)", text):
            key = field[1].casefold()
            key = {"формы": "forms", "синонимы": "avoid"}.get(key, key)
            if not current or key not in ("forms", "avoid") or key in fields:
                issues.append(f"{source} — проверьте поле {field[1]}")
            else:
                fields[key] = _variants(field[2])
        elif current:
            content.append(text)
    if current:
        yield from finish()
    if not count:
        issues.append(f"{name} — нет определений **Term**:")


def _document(root, name):
    if Path(name).suffix != ".md" or not safe(root, name):
        raise ValueError(f"Недоступный Markdown-документ проекта: {name}")
    return root / name


def _optional(root, name):
    path = root / name
    if path.exists() or path.is_symlink():
        return _document(root, name)
    return None


def project_file(root, directory=None, domain=None):
    """The map selects one bounded context. No inference from a package name."""
    if directory:
        proposal = _optional(root, (directory / "proposal.md").relative_to(root).as_posix())
        names = [s.partition(":")[2].strip() for _, s in trace._lines(proposal)
                 if s.startswith(("Glossary:", "Глоссарий:"))] if proposal else []
        if names:
            if len(names) != 1 or not names[0]:
                raise ValueError("Укажите один непустой контекст Glossary: в proposal.md")
            domain = names[0]
    mapping = _optional(root, MAP)
    if not mapping:
        if domain:
            raise ValueError(f"Для области «{domain}» нужна карта {MAP}")
        path = _optional(root, NAME)
        if not path and (legacy := _optional(root, "CONTEXT.md")):
            if any(s.casefold() in ("## language", "## глоссарий") for _, s in trace._lines(legacy)):
                return legacy
        return path
    targets = []
    for _, text in trace._lines(mapping):
        match = re.match(r"[-*]\s+\[([^]]+)\]\(([^)]+)\)", text)
        if match and domain and _key(match[1]) == _key(domain):
            targets.append(Path(match[2]))
    if len(targets) != 1 or targets[0].name != NAME:
        raise ValueError(f"{MAP} — укажите один контекст через "
                         + ("Glossary: в proposal.md" if directory else "--domain"))
    return _document(root, targets[0].as_posix())


def _prose(text):
    """Preserve line numbers and allow soft wraps only within a paragraph."""
    lines = [""] * len(text.splitlines())
    for line, raw in trace._visible_lines(text, prose=True):
        value = LINK.sub(r"\1", raw)
        if re.match(r"^(?:[-*+] |#|\||\d+[.)] )", value):
            value = "·" + value
        lines[line - 1] = _key(value)
    return "\n".join(lines)


class Vocabulary:
    def __init__(self, entries, issues):
        self.issues = issues
        self.entries = entries
        self.names = {}
        self.conflicts = {}
        definitions = defaultdict(set)
        spellings = defaultdict(list)
        for entry in entries:
            definitions[_key(entry.term)].add((entry.definition, entry.source))
            for alias, names in ((False, (entry.term, *entry.forms)), (True, entry.aliases)):
                for name in names:
                    spellings[_key(name)].append((entry, alias))
        for spelling, pairs in spellings.items():
            entry, alias = pairs[0]
            meanings = definitions[_key(entry.term)]
            if (len({d for d, _ in meanings}) > 1
                    or len({(_key(e.term), a) for e, a in pairs}) > 1):
                sources = {e.source for e, _ in pairs} | {s for _, s in meanings}
                self.conflicts[spelling] = f"Неоднозначно «{spelling}» — {', '.join(sorted(sources))}"
            else:
                self.names[spelling] = entry, alias
        alternatives = "|".join(re.escape(s).replace(r"\ ", r"[ \n]") for s in sorted(spellings, key=len, reverse=True))
        self.pattern = re.compile(r"(?<![\w-])(?:" + alternatives + r")(?![\w-])") if alternatives else None

    def select(self, passages, *, audit=False):
        terms, warnings = {}, {}
        issues = list(self.issues)
        queue = deque(self.entries if audit else [])
        if audit:
            issues.extend(self.conflicts.values())

        def resolve(spelling, address, *, owner=None, follow=True):
            if spelling not in self.names:
                issue = self.conflicts.get(spelling, f"Нет определения «{spelling}»")
                if not audit or spelling not in self.conflicts:
                    issues.append(f"{address} — {issue}")
                return
            entry, alias = self.names[spelling]
            if owner and entry.level > owner.level:
                if follow:
                    issues.append(f"{address} — «{spelling}» доступно только в {entry.source}")
                return
            if alias:
                warnings[address, spelling] = dict(source=address, alias=spelling, term=entry.term)
            if follow and not (owner and audit) and _key(entry.term) not in terms:
                terms[_key(entry.term)] = entry.summary()
                if not audit:
                    queue.append(entry)

        def scan(address, prose, owner=None):
            if not self.pattern:
                return
            offset = line = 0
            for match in self.pattern.finditer(prose):
                line += prose.count("\n", offset, match.start())
                offset = match.start()
                source = f"{address}:{line + 1}" if audit and not owner else address
                resolve(_key(match[0]), source, owner=owner, follow=not owner)

        for address, text in passages:
            if text:
                scan(address, _prose(text))
        while queue:
            entry = queue.popleft()
            prose = _prose(entry.definition)
            scan(entry.source, prose, entry)
            for label in re.findall(r"\*\*([^*]+)\*\*", prose):
                resolve(_key(label), entry.source, owner=entry)
        return {"terms": list(terms.values()), "warnings": list(warnings.values()),
                "issues": list(dict.fromkeys(issues))}


def load(root, directory=None, domain=None):
    package = Path(__file__).resolve().parent
    guide = package / "guides/language.md"
    if not guide.parent.exists():
        guide = package.parent / GUIDE
    entries, issues = [], []
    if guide.resolve() != guide or not guide.is_file():
        issues.append(f"Нет оригинала {GUIDE}")
    else:
        entries.extend(_entries(guide, GUIDE, issues, 0))
    try:
        path = project_file(root, directory, domain)
        if path:
            entries.extend(_entries(path, path.relative_to(root).as_posix(), issues, 1))
    except (OSError, ValueError) as error:
        issues.append(str(error))
    if directory:
        local = (directory / NAME).relative_to(root).as_posix()
        try:
            if path := _optional(root, local):
                entries.extend(_entries(path, local, issues, 2))
        except (OSError, ValueError) as error:
            issues.append(str(error))
    return Vocabulary(entries, issues)


_STOP = set("""для как что это если или без при после перед пока когда чтобы где его все только
    уже также либо нет есть должен должна требуется агент система может один от зависит
    the and for with when then that must shall scenario requirement should spydell openspec""".split())


def _candidates(passages, vocabulary):
    """Rank repeated phrases by distinct lines. Never infer equivalence."""
    found = defaultdict(set)
    for address, text in passages:
        if re.fullmatch(r"·## (added|modified|removed|renamed) requirements", text):
            continue
        prose = text
        if vocabulary.pattern:
            prose = vocabulary.pattern.sub(".", prose)
        words = []
        for token in re.findall(r"[^\W\d_]+|[^\s]", prose):
            if len(token) < 3 or token in _STOP:
                words.clear()
                continue
            words.append(token)
            for size in range(2, min(len(words), 4) + 1):
                found[" ".join(words[-size:])].add(address)
    ranked = sorted((phrase for phrase, refs in found.items() if len(refs) > 1),
                    key=lambda p: (-len(found[p]), -len(p), p))
    result = []
    for phrase in ranked:
        if any(f" {phrase} " in " " + row["phrase"] + " " and found[phrase] == found[row["phrase"]]
               for row in result):
            continue
        result.append(dict(phrase=phrase, lines=len(found[phrase]), examples=sorted(found[phrase])[:2]))
        if len(result) == 12:
            break
    return result


def audit(root, directory=None, domain=None, paths=None):
    vocabulary = load(root, directory, domain)
    if paths is not None:
        paths = [_document(root, p) for p in dict.fromkeys(paths)]
        documents = [(str(path.relative_to(root)), path.read_text(encoding="utf-8")) for path in paths]
        result = vocabulary.select(documents, audit=True)
        passages = ((f"{name}:{line}", text) for name, body in documents
                    for line, text in enumerate(_prose(body).splitlines(), 1) if text)
        result["files"] = len(paths)
        result["candidates"] = _candidates(passages, vocabulary)
    else:
        result = vocabulary.select([], audit=True)
        result["index"] = {entry.term: entry.source for entry, _ in vocabulary.names.values()}
    return dict(result, operation="glossary", change=directory.name if directory else None,
                complete=not result["issues"], authorized=False)


def for_task(root, directory, view, requirements, rows):
    def passages():
        for key in ("user_goal", "criterion", "constraints"):
            yield key, view.get(key)
        yield "project_goal", view["project_goal"].get("text")
        if view["task"]:
            yield "task", view["task"]["text"]
        for item in view["scope_context"]["items"]:
            yield item["sources"][0], item.get("text")
        for address, rule in requirements.items():
            yield address, rule["title"]
            yield address, rule["rule"]
        for row in rows:
            yield row["spec"], row["scenario"]
            yield row["spec"], row["criteria"]

    result = load(root, directory).select(passages())
    # Keep a single source path per file in the token-sensitive task view.
    grouped = {}
    for item in result["terms"]:
        path, _, line = item["source"].rpartition(":")
        grouped.setdefault(path, []).append([int(line), item["term"], item["definition"]])
    result["terms"] = grouped
    return result


def project_stamp(directory):
    """Include the selected external glossary in the same read guard as the package."""
    from .compat import stamp

    if directory.parent.name != "changes" or directory.parent.parent.name != "openspec":
        return {}
    root = directory.parents[2]
    result = {root / MAP: stamp(root / MAP)}
    try:
        path = project_file(root, directory)
    except (OSError, ValueError):
        result[root / MAP] = "unresolved", result[root / MAP]
    else:
        if path:
            result[path] = stamp(path)
    return result
