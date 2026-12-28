"""Deterministic Cases projection and drift detection."""

import os
import re
from html import escape
from urllib.parse import quote
from .. import links, trace
from ..readiness import normalize_qa_header, qa_issues
from ..resource_writer import MARK
from .plan import digest
from .schema import require
from .inputs import local

HEADER = "| ID | Role | Preconditions | Actions | Expected result | Observed by | Scenario | Executor |"


def _parts(document):
    raw = document.splitlines(keepends=True)
    visible = dict(trace.acceptance_lines(document))
    found = []
    section = None
    for line, text in visible.items():
        if heading := re.match(r"^#{1,6}\s+(.+?)\s*$", text):
            section = heading[1].casefold()

        if not text.startswith("|"):
            continue
        columns = normalize_qa_header(text.strip("|").split("|"))
        if "id" not in columns or "scenario" not in columns:
            continue
        require(
            section in (None, "cases", "кейсы", "сценарии проверки"),
            "Cases",
            "unexpected section",
        )
        require(len(columns) in (2, 8), "Cases", "ambiguous columns")
        require(re.fullmatch(r"\|[ :|\-]+", visible.get(line + 1, "")), "Cases")
        stop = line + 1
        while stop < len(raw) and raw[stop].lstrip().startswith("|"):
            stop += 1
        found.append(
            (
                "".join(raw[: line - 1]),
                "".join(raw[line - 1 : stop]),
                "".join(raw[stop:]),
            )
        )
    require(len(found) == 1, "Cases", "expected one QA table")
    return found[0]


def check_projection(source, plan):
    if "projection_digest" in plan:
        try:
            if plan["projection_digest"] == digest("") and not qa_issues(source):
                return
            table = _parts(source)[1]
        except ValueError as exc:
            raise ValueError("projection_conflict: acceptance/qa-plan.md") from exc
        require(
            digest(table) == plan["projection_digest"],
            "projection_conflict",
            "acceptance/qa-plan.md",
        )


def _cell(value):
    return escape(" ".join(value.split()), quote=False).replace("|", r"\|")


def _project(project, path, source, state, *, empty_preconditions="None"):
    rows = {
        r["check_id"]: r
        for r in state["obligations"]
        if trace.CASE.fullmatch(r["check_id"])
    }
    if (
        not rows
        and not qa_issues(source)
        and not any(line.startswith("|") for _, line in trace.acceptance_lines(source))
    ):
        return source, digest("")
    head, old, tail = _parts(source)
    eol = "\r\n" if "\r\n" in old else "\n"
    lines = [HEADER, "|" + " --- |" * 8]
    marks = {m[2]: m[0] for m in MARK.finditer(old)}
    catalog = local(project.root, state["plan"]["catalog"])
    errors = []
    for _, record in trace._rows(path, errors, lines=list(trace.acceptance_lines(old))):
        code = record.get("id")
        require(
            code in rows,
            f"testing.yaml.checks.{code}.case",
            "explicit mapping required",
        )
    if errors:
        raise ValueError(str(errors))
    for code, row in sorted(rows.items()):
        card = state["cards"][row["case"]]
        target = catalog.parent / "cases" / (row["case"] + ".yaml")
        link = quote(os.path.relpath(target, path.parent))
        targets = {tuple(item) for item in row["scenarios"]}
        titles = [item[2] for item in targets]
        unique = [title for _, _, title in row["scenarios"] if titles.count(title) == 1]
        require(unique, f"Cases.{code}", "ambiguous scenario")
        scenario = unique[0]
        cells = [
            code,
            _cell(card["role"]),
            ", ".join(card["preconditions"]) or empty_preconditions,
            f"[{row['case']}]({link}) `{row['case_revision']}`",
            _cell(card["steps"][-1]["expect"]),
            _cell(card["steps"][-1]["observe"]),
            scenario.replace("|", r"\|"),
            f'{row["executor"]} <a id="qa-{code.lower()}"></a>{marks.get(code, "")}',
        ]
        lines.append("| " + " | ".join(cells) + " |")
    table = eol.join(lines) + eol
    document = head + table + tail
    parts = list(links.parse(path.name, document))
    for code in rows:
        require(
            links.address(path.name, document, parts, "qa-" + code.lower()),
            f"Cases.{code}",
            "anchor conflict",
        )
    errors = qa_issues(document)
    if errors:
        raise ValueError(str(errors))
    return document, digest(table)


def verify_projection(project, path, source, state):
    _, stamp = _project(project, path, source, state)
    if stamp != state["plan"]["projection_digest"] and "| Нет |" in source:
        # Older projections signed the Russian placeholder for empty preconditions.
        _, stamp = _project(project, path, source, state, empty_preconditions="Нет")
    require(
        stamp == state["plan"]["projection_digest"], "stale_inputs", "Cases, run sync"
    )
