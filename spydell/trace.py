"""Structural coverage of a change, independent of evidence and approval."""

import re
from collections import defaultdict
from functools import cached_property
from pathlib import Path
from typing import NamedTuple

from .formats import decode_json
from .domain import scenario_id

EVIDENCE_SCOPE = (
    "Проверка полноты записей формальная. Содержание доказательств, "
    "фактическую сборку и результаты проверяет человек или агент."
)


class _Scenario(NamedTuple):
    path: str
    requirement: str
    title: str
    line: int

    @property
    def location(self):
        return f"{self.path}:{self.line}"

    def matches_path(self, path):
        relative = self.path.removeprefix("specs/")
        return path in (self.path, relative, relative.removesuffix("/spec.md"))


def _lines(path, *, preserve_indent=False):
    """Keep source line numbers while ignoring fenced examples and comments."""
    return _visible_lines(path.read_text(encoding="utf-8"), preserve_indent=preserve_indent)


def acceptance_lines(body):
    """Keep inline IDs and proof links, but never treat code blocks as records."""
    return _visible_lines(body, prose=True, inline_placeholder=None, skip_indented=True)


_LIST_ITEM = re.compile(r"(?:[-+*]|[0-9]{1,9}[.)])( +|$)")
_THEMATIC_BREAK = re.compile(r"(?:\* *){3,}|(?:- *){3,}")
_FENCE = re.compile(r"```+|~~~+")


def _list_content(line, indent, margins):
    """Retain the content column of each active list item across blank lines."""
    while margins[-1] > indent:
        margins.pop()
    start = indent
    while start < margins[-1] + 4 and (item := _LIST_ITEM.match(line, start)):
        if _THEMATIC_BREAK.fullmatch(line, start):
            break
        padding = len(item[1])
        start = item.end()
        if not padding or padding > 4:
            # Empty items and indented code give the marker one space.
            margins.append(start - padding + 1)
            break
        margins.append(start)
    return start


def _visible_lines(
    body, *, preserve_indent=False, prose=False, inline_placeholder=" ", skip_indented=False
):
    fence = None
    margins = [0]
    comment = False

    def replace(match):
        nonlocal comment
        if match[1]:
            return match[0] if inline_placeholder is None else inline_placeholder
        comment = not match[0].endswith("-->")
        return " "

    for line, raw in enumerate(body.splitlines(), 1):
        text = raw.strip()
        expanded = raw.expandtabs(4)
        indent = len(expanded) - len(expanded.lstrip(" "))
        if fence:
            marker, margin = fence
            # Dedenting out of a list item ends even an unclosed example.
            if not text or indent >= margin:
                if indent < margin + 4 and text.startswith(marker) and not text.strip(marker[0]):
                    fence = None
                continue
            fence = None
        if not comment and text:
            start = _list_content(expanded, indent, margins)
            if skip_indented and start >= margins[-1] + 4:
                continue
            match = _FENCE.match(expanded, start)
            if match and (match[0][0] != "`" or "`" not in expanded[match.end():]):
                fence = match[0], margins[-1]
                continue
            # A list margin may delimit a fence, but cannot promote indented
            # examples to standalone review fields or evidence records.
            if skip_indented and indent >= 4:
                continue
        if prose:
            # Only prose can open a comment. A literal <!-- in code is inert.
            if comment:
                _, end, text = text.partition("-->")
                if not end:
                    continue
                comment = False
            text = re.sub(r"(`+)[^`\n]*\1|<!--.*?(?:-->|$)", replace, text)
            yield line, text.strip()
        elif comment or text.startswith("<!--"):
            comment = "-->" not in text
        else:
            yield line, raw.rstrip() if preserve_indent else text


def _scenarios(directory, issues, *, headings):
    # Keep every position until a row resolves uniquely, including within a file.
    by_title = defaultdict(list)
    identities = set()
    for spec in sorted((directory / "specs").rglob("*.md")):
        path = spec.relative_to(directory).as_posix()
        removed = False
        requirement = None
        empty = None
        headings[path] = {}
        for line, text in _lines(spec):
            if text.startswith(("## ", "### ", "#### ")):
                headings[path][line] = text
            if text.startswith(("## ", "### Requirement:")):
                if empty:
                    issues.append(empty)
                empty = requirement = None
            if text.startswith("## "):
                removed = "REMOVED" in text.upper()
            elif not removed and text.startswith("### Requirement:"):
                requirement = text.split(":", 1)[1].strip()
                empty = f"{path}:{line}: нет сценария для «{requirement}»"
            elif not removed and text.startswith("#### Scenario:"):
                title = text.split(":", 1)[1].strip()
                if not title or not requirement:
                    issues.append(f"{path}:{line}: нет требования или имени сценария")
                    continue
                empty = None
                stable = scenario_id(title)
                if stable:
                    if stable in identities:
                        issues.append(f"{path}:{line}: повтор ID сценария {stable}")
                    identities.add(stable)
                by_title[stable or title].append(_Scenario(path, requirement, title, line))
        if empty:
            issues.append(empty)
    return by_title


# Normalize only header cells so IDs, user text, evidence and column order survive.
_LEGACY_COLUMNS = {
    "источник": "source", "основание": "source", "источники": "source",
    "сценарий": "scenario", "требование": "requirement", "возможность": "capability",
    "путь возможности": "capability path", "путь": "path", "задачи": "tasks",
    "где реализовано": "implementation", "тест": "test", "тест или qa": "test or qa",
    "кейс": "case", "статус": "status", "доказательство": "evidence", "профиль": "profile",
}


def _column_name(text):
    label = text.casefold()
    return _LEGACY_COLUMNS.get(label, label)


# Same table conventions as skills/spydell/scripts/check.py, with row locations.
def _rows(path, issues, *, keys=("scenario",), lines=None):
    header = []
    if lines is None:
        lines = list(acceptance_lines(path.read_text(encoding="utf-8")))
    for index, (line, text) in enumerate(lines):
        if not text.startswith("|"):
            continue
        cells = [
            cell.strip().replace("\\|", "|")
            for cell in re.split(r"(?<!\\)\|", text.strip("|"))
        ]
        if index + 1 < len(lines) and re.fullmatch(r"\|[ :|\-]+", lines[index + 1][1]):
            header = [_column_name(cell) for cell in cells]
            continue
        if not set(keys).intersection(header) or all(
            set(c) <= set("-: ") for c in cells
        ):
            continue
        location = f"{path.name}:{line}"
        if len(header) != len(cells) or len(set(header)) != len(header):
            issues.append(f"{location}: проверьте число ячеек и заголовки таблицы")
            continue
        yield location, dict(zip(header, cells))


def _resolve(row, by_title, location, issues, *, qa_targets=None):
    title = row.get("scenario", "")
    requirement = row.get("requirement", "")
    path = next(
        (
            row[key]
            for key in (
                "capability",
                "capability path",
                "path",
            )
            if key in row
        ),
        "",
    )
    path = path.strip("`")
    if link := re.fullmatch(r"\[[^]]*\]\(([^)#]+)(?:#[^)]*)?\)", path):
        path = link[1]
    if path.startswith("../specs/"):
        path = path.removeprefix("../")
    matches = [
        item
        for item in by_title.get(scenario_id(title) or title, ())
        if (
            item.requirement == requirement
            or (qa_targets is not None and not requirement)
        )
        and (not path or item.matches_path(path))
        and (not qa_targets or item in qa_targets)
    ]
    if len(matches) == 1:
        return matches[0]
    target = f"{path} «{requirement}» / «{title}»"
    if matches:
        positions = ", ".join(item.location for item in matches)
        issues.append(f"{location}: неоднозначная ссылка {target}: {positions}")
    else:
        issues.append(f"{location}: не найден сценарий {target}")
    return None


class Trace:
    """Request-local source facts. Never store a readiness or evidence verdict."""

    def __init__(self, directory, *, matrix_text=None, qa_text=None, publication=None):
        self.publication = publication
        self.matrix_text = matrix_text
        self.qa_text = qa_text
        self.directory = directory
        self.path = directory / "acceptance/spec-matrix.md"
        self.headings = {}
        self.qa_targets = {}
        self._checks = {}
        self._reports = {}

    @cached_property
    def coverage(self):
        links = {}
        issues = inspect(self.directory, collect=links, index=self)
        return links, issues

    def report(self, name, issues):
        if name not in self._reports:
            errors = []
            path = self.directory / name
            try:
                data = _structured(path) if name == RESULTS else _legacy(path, name, errors)
            except (ValueError, RecursionError):
                errors.append(f"{name} — неверный формат или повтор ключа")
                data = None
            self._reports[name] = data, errors
        data, errors = self._reports[name]
        issues.extend(errors)
        return data

    @cached_property
    def _parsed(self):
        issues, rows = [], []
        if self.path.is_file():
            lines = list(acceptance_lines(self.matrix_text)) if self.matrix_text is not None else None
            for location, row in _rows(self.path, issues, lines=lines):
                rows.append((location, row, len(issues)))
        return rows, issues

    def rows(self, issues):
        # Replay malformed rows in source order among consumer-specific errors.
        rows, errors = self._parsed
        start = 0
        for location, row, stop in rows:
            issues.extend(errors[start:stop])
            start = stop
            yield location, row
        issues.extend(errors[start:])

    def checks(self, test):
        if test not in self._checks:
            self._checks[test] = check_ids(test)
        return self._checks[test]


def inspect(directory: Path, *, collect=None, index=None) -> list[str]:
    """Check matrix rows in both directions and resolve QA references by case."""
    issues = []
    index = index or Trace(directory)
    by_title = _scenarios(directory, issues, headings=index.headings)
    if collect is not None:
        for group in by_title.values():
            for item in group:
                collect[item] = []
    if not index.path.is_file():
        return [*issues, "Нет acceptance/spec-matrix.md"]
    if not by_title:
        issues.append("Нет сценариев в specs для сверки spec-matrix.md")

    covered = set()
    links = defaultdict(dict)
    has_rows = False
    for location, row in index.rows(issues):
        has_rows = True
        item = _resolve(row, by_title, location, issues)
        if item and collect is not None:
            collect[item].append((location, row))
        test = test_name(row)
        if test.strip(" ;—-").lower() in {"", "todo", "tbd", "?"}:
            issues.append(f"{location}: нет проверки для сценария")
        elif item:
            _, mixed = index.checks(test)
            for label in mixed:
                issues.append(
                    f"{location} — разделите техническую проверку и QA точкой с запятой «{label}»"
                )
            covered.add(item)
            for case in re.findall(r"\bQ(?:A-)?[0-9]+\b", test):
                links[case][item] = location
    if by_title and not has_rows:
        issues.append("spec-matrix.md — строки не распознаны. Проверьте столбец Scenario и заполнение таблицы")
    for scenarios in by_title.values():
        for item in scenarios:
            if item not in covered:
                issues.append(
                    f"{item.location}: нет строки spec-matrix.md для «{item.requirement}» / «{item.title}»"
                )

    plan = directory / "acceptance/qa-plan.md"
    cases = set()
    has_case_ids = False
    if plan.is_file():
        body = index.qa_text if index.qa_text is not None else plan.read_text(encoding="utf-8")
        lines = list(acceptance_lines(body))
        for location, row in _rows(plan, issues, lines=lines):
            case = row.get("id", "")
            if case and not re.fullmatch(r"Q(?:A-)?[0-9]+", case):
                issues.append(f"{location}: ID кейса должен иметь формат Q01 или QA-1: «{case}»")
                continue
            if not case or case in cases:
                issues.append(f"{location}: пустой или повторный ID проверки «{case}»")
                continue
            cases.add(case)
            target = _resolve(
                row,
                by_title,
                f"{location} ({case})",
                issues,
                qa_targets=links.get(case, {}),
            )
            if target:
                index.qa_targets[case] = target
        # ID also occurs in author notes outside the Cases table.
        if not cases and not links:
            has_case_ids = any(CASE.fullmatch(row["id"]) for _, row in _rows(plan, [], keys=("id",), lines=lines))
    if (links or has_case_ids) and not cases:
        issues.append("qa-plan.md — проверки не распознаны. Проверьте столбцы ID и Scenario"
                      if plan.is_file() else "Нет acceptance/qa-plan.md")
    for case, targets in links.items():
        if case not in cases:
            issues.append(
                f"{', '.join(targets.values())}: нет соответствующего сценария {case} в qa-plan.md"
            )
    return issues


RESULTS = "acceptance/results.json"
QA = "acceptance/qa-report.md"
TECHNICAL = "acceptance.md"
CASE = re.compile(r"\bQ(?:A-)?[0-9]+\b")


def test_name(row):
    return "; ".join(
        row[k].strip(" —-")
        for k in ("test", "qa", "test or qa")
        if row.get(k, "").strip(" —-")
    )


def check_ids(test):
    """Only explicit IDs count. An unresolved label never borrows a sibling proof."""
    ids, notes = {}, []
    for part in test.split(";"):
        part = part.strip()
        if not part:
            continue
        cases = CASE.findall(part)
        if cases:
            ids.update(dict.fromkeys(cases, QA))
            if not re.fullmatch(
                r"(?:Q(?:A-)?[0-9]+)(?:(?:\s*[,/]\s*|\s+(?:и|and)\s+)Q(?:A-)?[0-9]+)*",
                part,
            ):
                notes.append(part)
        else:
            ids[part] = TECHNICAL
    return ids, notes


def _structured(path):
    data = decode_json(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"revision", "build", "checks"}:
        raise ValueError("Нужны revision, build и checks")
    if not isinstance(data["checks"], list) or not all(
        isinstance(data[k], str) and data[k].strip() for k in ("revision", "build")
    ):
        raise ValueError("Неверный формат источника")
    rows = []
    for i, row in enumerate(data["checks"]):
        if (
            not isinstance(row, dict)
            or set(row) != {"id", "status", "proof"}
            or not all(isinstance(value, str) for value in row.values())
        ):
            raise ValueError(f"Проверьте checks/{i}")
        rows.append((f"{RESULTS}#/checks/{i}", row["id"], row["status"], row["proof"]))
    return data["revision"], data["build"], rows


def _legacy(path, name, issues):
    lines = list(acceptance_lines(path.read_text(encoding="utf-8")))

    def field(pattern):
        values = [
            m[1].strip()
            for _, line in lines
            if (m := re.fullmatch(pattern, line, re.IGNORECASE))
        ]
        return values[0] if len(values) == 1 else ""

    rows = []
    for pos, row in _rows(path, issues, keys=("status",), lines=lines):
        case = row.get("id", row.get("case", ""))
        if case:
            rows.append(
                (
                    name + ":" + pos.rsplit(":", 1)[1],
                    case,
                    row.get("status", ""),
                    row.get("evidence", ""),
                )
            )
    return (
        field(r"(?:Редакция плана|Plan revision):\s*(\S+)"),
        field(r"(?:Сборка|Build):\s*(.+)"),
        rows,
    )


def has_proof(value):
    return isinstance(value, str) and any(
        not char.isspace() and char not in "—-" for char in value
    )


def check_status(value):
    """Preserve success, negative and unknown results across derived views."""
    label = value.strip().lower() if isinstance(value, str) else ""
    if label in ("пройден", "passed", "pass"):
        return "passed"
    if label in ("failed", "fail", "не пройден", "провален"):
        return "failed"
    if label in ("blocked", "заблокирован"):
        return "blocked"
    return "missing" if label == "missing" else "unknown"


def results(directory, version, required, build=None, *, index=None, details=None):
    """Match the entire matrix before selecting rows for display."""
    index = index or Trace(directory)
    issues, sources, records = [], {}, {}
    if not required:
        issues.append("Нет проверок в матрице")
    if (directory / "acceptance/testing.yaml").exists():
        if not index.publication:
            return {}, {}, [*issues, "Нет источника для проверки публикации v2"]
        return index.publication(version, required, build, issues, details)
    structured = (directory / RESULTS).is_file()
    if structured and any((directory / name).exists() for name in (TECHNICAL, QA)):
        issues.append("Смешаны results.json и отчёты Markdown. Выберите один источник.")
    for name in [RESULTS] if structured else sorted(set(required.values())):
        path = directory / name
        if not path.is_file():
            issues.append(f"Нет {name}. Подтверждение результатов отсутствует.")
            continue
        data = index.report(name, issues)
        if data is None:
            continue
        rev, actual, rows = data
        sources[name] = {"revision": rev, "build": actual}
        if rev != version:
            issues.append(f"{name} — не подтверждена текущая редакция плана")
        if (
            not actual
            or not re.match(r"\w", actual)
            or (build is not None and actual != build)
        ):
            issues.append(f"{name} — отсутствует или не совпадает сборка")
        for pos, case, status, proof in rows:
            case = case.strip()
            if not case or case in records:
                issues.append(f"{pos} — пустой или повторный ID {case}")
                continue
            if not structured and case in required and name != required[case]:
                issues.append(f"{pos} — неверный источник {case}")
                continue
            records[case] = {
                "status": check_status(status),
                "reported_status": status.strip(),
                "proof": proof.strip(),
                "source": pos,
            }
    if len({s["build"] for s in sources.values()}) > 1:
        issues.append("Отчёты относятся к разным сборкам")
    for case in required:
        row = records.get(case)
        if row is None:
            issues.append(
                f"Нет результата {case} в {RESULTS if structured else required[case]}"
            )
        elif check_status(row["status"]) != "passed" or not has_proof(row["proof"]):
            issues.append(
                f"{row['source']}: {case} — {row['status']}, проверить доказательство"
            )
    return sources, records, issues


def evidence(directory: Path, version: str, build=None, *, index=None, details=None, observations=None) -> list[str]:
    """Cross-check a reported run independently of the planning matrix."""
    index = index or Trace(directory)
    if not index.path.is_file():
        return ["Нет матрицы"]
    issues, required = [], {}
    for source, row in index.rows(issues):
        ids, notes = index.checks(test_name(row))
        required.update(ids)
        issues.extend(
            f"acceptance/{source} — уточнить смешанную проверку {label}"
            for label in notes
        )
    sources, rows, errors = results(directory, version, required, build, index=index, details=details)
    if observations is not None:
        observations.update({key: rows.get(key, {"source": source, "status": "missing"})
                             for key, source in required.items()})
    return issues + errors
