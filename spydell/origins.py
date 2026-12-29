"""Read-only scenario provenance. Coverage, acceptance and authority stay separate."""

import hashlib
import re
from collections import Counter
from pathlib import Path

from . import links, trace
from .document_paths import safe

CODE = re.compile(r"\bR\d+_Q\d+\b", re.I)
COLUMNS = {"capability", "capability path", "path", "requirement", "scenario", "profile",
           "source", "test", "test or qa", "qa", "implementation", "tasks", "status"}


def references(raw, level):
    codes = dict.fromkeys(code.upper() for code in CODE.findall(raw))
    result = [dict(relation="based_on", level=level, kind="decision", id=code,
                   resolution="unresolved") for code in codes]
    if not codes and raw.strip(" —-"):
        result.append(dict(relation="based_on", level=level, kind="unknown",
                           resolution="unresolved"))
    return result


def _maps(path, text, code=None, *, general=False):
    for ref in links.occurrences(text):
        if ref.relation not in ("reference", "rule", "req", "based_on"):
            continue
        dest, _, anchor = ref.target.partition("#")
        target = links.target(path, dest)
        if not re.fullmatch(r"docs/\.spydell/[^/]+/map\.md", target):
            continue
        if general and (CODE.fullmatch(anchor) or CODE.search(ref.label)):
            continue
        if not code or code == anchor.upper() or code in links.label_ids(ref.label):
            yield target


class MapScope:
    """Shared resolution for a package. A link specific to a decision wins."""
    def __init__(self, prefix, proposal, matrix):
        self.proposal = prefix + "proposal.md"
        self.table = prefix + "acceptance/spec-matrix.md"
        self.intro = matrix.split("\n|", 1)[0]
        self.text = proposal
        self.default = set(_maps(self.proposal, proposal))
        self.primary = set(_maps(self.table, self.intro, general=True))
        self.declared = {}

    def candidates(self, path, text, code):
        if code not in self.declared:
            self.declared[code] = (set(_maps(self.table, self.intro, code))
                                   or set(_maps(self.proposal, self.text, code))
                                   or self.primary or self.default)
        return set(_maps(path, text, code)) or self.declared[code]


def requirement_origins(project, index, rows):
    """Use explicit grounds in the rule only when a scenario has no Source column."""
    rules = {}
    for row in rows:
        if "origin" in row:
            continue
        path = row["path"]
        if path not in rules:
            rules[path] = {}
            title = None
            for number, line in trace._lines(index.directory / path):
                if line.startswith("### Requirement:"):
                    title = line.partition(":")[2].strip()
                    rules[path].setdefault(title, [])
                elif line.startswith("#"):
                    title = None
                elif title:
                    direct = re.match(
                        r"^(?:По|Основание|Based on|Source)[: ]+"
                        r"(R\d+_Q\d+(?:(?:,\s*| / | и | and )R\d+_Q\d+)*)\b", line, re.I)
                    codes = CODE.findall(direct[1]) if direct else []
                    maps = {}
                    for ref in links.occurrences(line):
                        if ref.relation in ("reference", "rule", "req", "based_on") and ref.target.partition("#")[0].endswith("map.md"):
                            for code in CODE.findall(ref.label):
                                codes.append(code)
                                maps[code.upper()] = list(_maps((index.directory / path).relative_to(project.planning).as_posix(), line, code.upper()))
                    if codes:
                        for item in references(" ".join(codes), "requirement"):
                            if item["id"] in maps:
                                item["declared"] = maps[item["id"]]
                            rules[path][title].append(dict(item, source=f"{path}:{number}"))
        refs = rules[path].get(row["requirement"], [])
        if refs:
            row["origin_refs"] = [ref.copy() for ref in refs]


def resolve(project, index, rows):
    """Use only the declared map. Never infer ownership from a global code match."""
    root = project.planning
    folder = index.directory.relative_to(root).as_posix()
    proposal = folder + "/proposal.md"
    proposal_text = (root / proposal).read_text(encoding="utf-8") if safe(root, proposal) else ""
    scope = MapScope(folder + "/", proposal_text,
                     index.path.read_text(encoding="utf-8") if index.path.is_file() else "")
    maps = {}
    for row in rows:
        for ref in row.get("origin_refs", []):
            if "id" not in ref:
                continue
            code = ref["id"]
            if "declared" in ref:
                # A direct but inaccessible link cannot fall back to another initiative.
                candidates = set(ref.pop("declared"))
            else:
                candidates = scope.candidates(scope.table, row.get("origin", ""), code)
            if len(candidates) != 1:
                if candidates:
                    ref["resolution"] = "ambiguous"
                continue
            path, = candidates
            ref["map"] = path
            if path not in maps:
                maps[path] = {}
                try:
                    if safe(root, path):
                        text = (root / path).read_text(encoding="utf-8")
                        for part in links.parse(path, text):
                            for name in part.ids:
                                maps[path].setdefault(name, []).append(part)
                except (OSError, UnicodeError):
                    pass
            matches = maps[path].get(code, [])
            if len(matches) == 1:
                ref.update(target=f"{path}:{matches[0].line}", resolution="resolved",
                           digest=hashlib.sha256(matches[0].text.encode()).hexdigest())
            elif matches:
                ref["resolution"] = "ambiguous"


def select(rows, decision, requirement, case):
    for row in rows:
        if decision and not any(r.get("id") == decision.upper() for r in row.get("origin_refs", [])):
            continue
        title = row["requirement"]
        if requirement and requirement not in (title, title.split(" ", 1)[0]):
            continue
        if case and case not in row["checks"]:
            continue
        yield row


def impact(rows, dependencies):
    tasks = sorted({n for row in rows for n in row["tasks"]})
    return dict(implemented_by=tasks,
                checked_by=sorted({n for row in rows for n in row["checks"]}),
                qa_cases=sorted({n for row in rows for n in row["qa_cases"]}),
                depends_on={n: dependencies[n] for n in tasks if dependencies.get(n)})


FIELDS = ("relation", "level", "kind", "id", "map", "resolution", "digest")


def snapshot(rows):
    """Compare semantic identities, never target line numbers."""
    result = Counter()
    for row in rows:
        raw = row.get("origin", "")
        refs = row.get("origin_refs", [])
        if not isinstance(raw, str) or not isinstance(refs, list):
            raise ValueError("Некорректное основание в матрице")
        key = (row["path"], row["requirement"], row.get("scenario_id") or row["scenario"])
        has_code = False
        for ref in refs:
            if not isinstance(ref, dict) or not all(isinstance(ref.get(k, ""), str) for k in FIELDS):
                raise ValueError("Некорректная ссылка в матрице")
            if ref.get("id"):
                has_code = True
                result[key, "", tuple(ref.get(k, "") for k in FIELDS)] += 1
        if raw.strip(" —-") and not has_code:
            result[key, raw, ()] += 1
    return result


def changes(delta):
    return [dict(path=p, requirement=r, scenario=s, origin=o or fields[3],
                 **{k: v for k, v in zip(FIELDS, fields) if v})
            for (p, r, s), o, fields in sorted(delta.elements())]
