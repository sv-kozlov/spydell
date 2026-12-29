#!/usr/bin/env python3
"""Check Spydell artifacts at gates. Prints {"valid": bool, "issues": [...]} as JSON; exit code 1 when invalid.

Each subcommand takes one or more paths, for example one per repository of a slice.

Subcommands:
  map <map.md>...                       decision codes, required sections, relative links
  roadmap <roadmap.md>... [--map PATH]  no slices, dependency cycles, unknown slices, ready-for-build with open decisions,
                                        Execution as <class>/<effort>, Parallel with within the wave and not a predecessor
  acceptance <acceptance.md>...         required sections, owner and next step for each "Not completed" item, every failed
                                        or blocked case of the sibling qa-report.md listed in "Not completed"
  qa <qa-report.md>...                  status of every case, evidence for passed cases
  trace <change-dir>...                 Requirement and Scenario -> spec-matrix row; scenario names in qa-plan and
                                        spec-matrix exist
  run <set-dir>...                      every launch in run-log.md matches a launch line of the map's Run contract
                                        in all options except brief, model, effort, directory, output and
                                        budget; launch tools are claude, codex, start_session and those in ../models.md
"""

import argparse
import json
from pathlib import Path
import re
import shlex
import sys

CODE = re.compile(r"\bR\d+[_.\-:]?Q\d+(?:[_.\-][a-z])?\b")
VALID_CODE = re.compile(r"^R\d+_Q\d+(?:_[a-z])?$")
# A bare Markdown destination can contain balanced parentheses.
DESTINATION = r"[^\s()]"
for _ in range(32):
    DESTINATION = rf"(?:[^\s()]|\({DESTINATION}*\))"
LINK = re.compile(rf'''\[[^\]\n]*\]\([ \t]*(?:<([^>]+)>|({DESTINATION}+))(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?[ \t]*\)''')
HEADING = re.compile(r"^(#{2,3})\s+(.*\S)\s*$")
MAP_SECTIONS = ["Purpose", "State", "Accepted decisions", "Open frontier"]
ACCEPTANCE_SECTIONS = ["Revisions", "Tests", "Review", "QA", "Recurring finding classes", "Not completed"]
READY = "ready-for-build"
CLASSES = {"strong", "medium", "light"}
EFFORTS = {"low", "medium", "high", "max"}
STATUSES = {"passed", "failed", "blocked"}

# Legacy vocabulary is translated only at the input boundary. Keep document prose, IDs,
# launch commands and the raw table headers exported by the dashboard and watcher intact.
SECTION_ALIASES = {
    "назначение": "purpose", "состояние": "state", "принятые решения": "accepted decisions",
    "область": "scope", "артефакты": "artifacts", "принятые упрощения": "accepted simplifications",
    "ещё не определено": "still undefined", "вне области": "out of scope",
    "требования к ревью": "review requirements", "специализированные заключения": "specialist assessments",
    "открытый фронтир": "open frontier", "следующий шаг": "next step", "общий вердикт": "overall verdict",
    "контракт прогона": "run contract", "сессии": "sessions", "команда": "team",
    "открытые вопросы": "open questions", "решения": "decisions", "срезы": "slices",
    "ревизии": "revisions", "тесты": "tests", "ревью": "review", "ревью по осям": "review",
    "review by dimension": "review", "повторившиеся классы": "recurring finding classes",
    "повторившиеся классы находок": "recurring finding classes", "не выполнено": "not completed",
}
FIELD_ALIASES = {
    "код": "code", "срез": "slice", "название": "slice", "title": "slice",
    "волна": "wave", "состояние": "state", "зависит от": "predecessors", "depends on": "predecessors",
    "предшественник": "predecessors", "предшественники": "predecessors", "predecessor": "predecessors",
    "openspec change": "change", "репозиторий": "repository", "repo": "repository",
    "исполнение": "execution", "параллельно с": "parallel with", "parallel": "parallel with",
    "статус": "status", "кейс": "case", "доказательство": "evidence", "доказательства": "evidence",
    "требование": "requirement", "сценарий": "scenario",
    "среда и запуск": "environment and launch", "запуск": "environment and launch", "что": "what",
    "тип": "type", "время": "time", "волна и срез": "wave and slice", "результат": "result",
    "модель, класс и effort": "model, class and effort",
    "владелец": "owner", "следующий шаг": "next step",
}
CLASS_ALIASES = {"сильная": "strong", "средняя": "medium", "лёгкая": "light", "легкая": "light"}
EFFORT_ALIASES = {"низкий": "low", "средний": "medium", "высокий": "high", "максимальный": "max"}
VALUE_ALIASES = {
    "нет": "none", "запуск": "launch", "действие": "action", "отвечен": "answered",
    "закрыт": "closed", "решён": "closed", "решен": "closed", "решение владельца": "owner decision",
}
STATUS_ALIASES = {
    "pass": "passed", "пройден": "passed",
    "fail": "failed", "не пройден": "failed", "провален": "failed",
    "заблокирован": "blocked",
}


def qa_status(value):
    label = value.strip().casefold()
    return STATUS_ALIASES.get(label, label)


def section_name(value):
    label = value.strip().casefold()
    if label in SECTION_ALIASES:
        return SECTION_ALIASES[label]
    # Legacy headings could include qualifiers such as a wave or review dimension.
    # English names are exact so "State machine" never counts as "State".
    for alias, canonical in SECTION_ALIASES.items():
        if not alias.isascii() and label.startswith(alias) and label[len(alias)] in " :—–-(":
            return canonical
    return label


def field_name(value):
    label = value.strip().casefold()
    return FIELD_ALIASES.get(label, label)


def field_value(value):
    label = value.strip(" `").casefold()
    return VALUE_ALIASES.get(label, label)


def execution_parts(value):
    model, _, effort = value.casefold().partition("/")
    model, effort = model.strip(), effort.strip()
    return CLASS_ALIASES.get(model, model), EFFORT_ALIASES.get(effort, effort)


def issue(issues, code, message, location=""):
    issues.append({"code": code, "message": message, "location": location})


def sections(text, level=2):
    """Map heading text to its body for headings of the given level."""
    result, current, body = {}, None, []
    for line in text.splitlines():
        match = HEADING.match(line)
        if match and len(match.group(1)) <= level:
            if current is not None:
                result[current] = "\n".join(body)
            current, body = (match.group(2) if len(match.group(1)) == level else None), []
        elif current is not None:
            body.append(line)
    if current is not None:
        result[current] = "\n".join(body)
    return result


def find_section(found, name):
    # Normalize lookup names too while consumers of the standalone script still use old names.
    target = section_name(name)
    return next((body for heading, body in found.items() if section_name(heading) == target), None)


def table_rows(text):
    """Return markdown table rows as dicts keyed by lower-cased header cells.

    A header is a row followed by a separator row. Rows after a blank line or prose without their own header
    continue the last table when the column count matches; otherwise they are keyed by position.
    """
    lines = [line.strip() for line in text.splitlines()]
    split = lambda line: [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
    is_separator = lambda line: line.startswith("|") and all(set(cell) <= set("-: ") for cell in split(line))
    rows, header, index = [], None, 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("|") and not is_separator(line):
            cells = split(line)
            if index + 1 < len(lines) and is_separator(lines[index + 1]):
                header, index = [cell.lower() for cell in cells], index + 2
                continue
            if header and len(header) != len(cells):
                rows.append({**dict(zip(header, cells)), "_mismatch": line})
            else:
                rows.append(dict(zip(header or [str(i) for i in range(len(cells))], cells)))
        index += 1
    return rows


def column(row, *names):
    return next((value for key, value in row.items() if key != "_mismatch" and any(name in key for name in names)), None)


def normalized_rows(text):
    for row in table_rows(text):
        normalized = {}
        for key, value in row.items():
            name = field_name(key)
            if name in normalized and normalized[name] != value:
                # Never let a second spelling silently overwrite a check result or launch.
                normalized["_mismatch"] = " | ".join(row)
            else:
                normalized[name] = value
        yield normalized


def check_map(path, issues):
    text = path.read_text(encoding="utf-8")
    found = sections(text)
    for name in MAP_SECTIONS:
        if find_section(found, name) is None:
            issue(issues, "map.section", f"Нет раздела «{name}»", str(path))
    for token in sorted(set(CODE.findall(text))):
        if not VALID_CODE.match(token):
            issue(issues, "map.code", f"Код «{token}» не в формате R<n>_Q<n> или R<n>_Q<n>_<буква>", str(path))
    decisions = find_section(found, "Accepted decisions") or ""
    seen = {}
    for row in normalized_rows(decisions):
        code = row.get("code", next(iter(row.values()), ""))
        if VALID_CODE.match(code):
            if code in seen:
                issue(issues, "map.duplicate", f"Код {code} записан в решениях дважды", str(path))
            seen[code] = True
    for bracketed, plain in LINK.findall(text):
        target = bracketed or plain
        if re.match(r"^[a-z]+://|^mailto:|^#", target):
            continue
        local = target.split("#", 1)[0]
        if local and not (path.parent / local).exists():
            issue(issues, "map.link", f"Ссылка ведёт на несуществующий путь: {target}", str(path))


FIELD = re.compile(r"^\s*[-*]?\s*\**([^:*|]+?)\**\s*:\s*(.*)$")
NO_DEPS = {"", "none", "—", "-"}


def split_ids(value):
    return [item.strip(" `") for item in re.split(r"[,;]", value or "") if field_value(item) not in NO_DEPS]


def parse_roadmap(text):
    """Return slices by ID from the Slices table and from '### <ID> — title' cards; table fields win.

    Each slice: id, title, wave, state, deps, change, repo, body (card lines), heading.
    """
    slices, current = {}, None

    def blank(ident):
        return {"id": ident, "title": "", "wave": "", "state": "", "deps": [], "change": "", "repo": "",
                "execution": "", "parallel": [], "body": [], "heading": ""}

    for line in text.splitlines():
        match = HEADING.match(line)
        if match and len(match.group(1)) == 3:
            heading = match.group(2)
            ident = heading.split()[0].rstrip(".:—-")
            current = slices.setdefault(ident, blank(ident))
            current["heading"] = heading
            title = re.sub(r"^\S+\s*[—–-]?\s*", "", heading).replace("**", "")
            current["title"] = re.sub(r"\s*\(.*?\)\s*$", "", title).strip(" *—-")
            continue
        if match:
            current = None
            continue
        if current is None:
            continue
        current["body"].append(line)
        field = FIELD.match(line)
        if not field:
            continue
        label, value = field_name(field.group(1)), field.group(2).strip()
        if label == "predecessors":
            current["deps"] += split_ids(value)
        elif label == "state":
            current["state"] = value.strip(" `")
        elif label == "wave":
            current["wave"] = (value.strip(" `").split() or [""])[0]
        elif label == "change":
            current["change"] = (re.findall(r"`([^`]+)`", value) or value.split() or [""])[0].strip("`")
        elif label == "repository":
            current["repo"] = value.strip(" `")
        elif label == "execution":
            current["execution"] = "" if field_value(value) in NO_DEPS else value.strip(" `")
        elif label == "parallel with":
            current["parallel"] += split_ids(value)
    table = find_section(sections(text), "Slices") or ""
    ordered = {}
    for row in normalized_rows(table):
        ident = row.get("id", "").strip(" `")
        if not ident:
            continue
        if ident in ordered:
            ordered[ident]["duplicate"] = True
            continue
        slice_ = slices.get(ident) or blank(ident)
        slice_["title"] = (row.get("slice") or slice_["title"] or ident).strip()
        slice_["wave"] = (row.get("wave") or slice_["wave"]).strip(" `")
        slice_["state"] = (row.get("state") or slice_["state"]).strip(" `")
        slice_["deps"] = split_ids(row.get("predecessors")) or slice_["deps"]
        slice_["change"] = (row.get("change") or slice_["change"]).strip(" `")
        slice_["repo"] = (row.get("repository") or slice_["repo"]).strip(" `")
        execution, parallel = row.get("execution"), row.get("parallel with")
        if execution is not None:
            slice_["execution"] = "" if field_value(execution) in NO_DEPS else execution.strip(" `")
        if parallel is not None:
            slice_["parallel"] = split_ids(parallel)
        slice_["body"] = slice_["body"] + [" | ".join(value for key, value in row.items() if key != "_mismatch")]
        ordered[ident] = slice_
    for ident, slice_ in slices.items():
        ordered.setdefault(ident, slice_)
    for slice_ in ordered.values():
        slice_["title"] = slice_["title"] or slice_["id"]
        if not slice_["wave"]:
            wave = re.match(r"^[Ww](\d+)", slice_["id"])
            slice_["wave"] = wave.group(1) if wave else ""
    return ordered


def check_roadmap(path, map_path, issues):
    slices = parse_roadmap(path.read_text(encoding="utf-8"))

    def ancestors(name, seen=None):
        seen = set() if seen is None else seen
        for dep in slices.get(name, {}).get("deps", []):
            if dep not in seen:
                seen.add(dep)
                ancestors(dep, seen)
        return seen

    if not slices:
        issue(issues, "roadmap.empty", "Срезов нет: ни таблицы «Slices», ни карточек «### <ID> — название»", str(path))
    for name, slice_ in slices.items():
        if slice_.get("duplicate"):
            issue(issues, "roadmap.duplicate", f"Срез {name} записан в таблице «Slices» дважды", str(path))
        for dep in slice_["deps"]:
            if dep not in slices:
                issue(issues, "roadmap.unknown", f"{name} зависит от неизвестного среза {dep}", str(path))
        if slice_["execution"]:
            model, effort = execution_parts(slice_["execution"])
            if model not in CLASSES or effort not in EFFORTS:
                issue(issues, "roadmap.execution",
                      f"{name}: «Execution: {slice_['execution']}» — нужно <class>/<effort>: "
                      "strong|medium|light / low|medium|high|max", str(path))
        for other in slice_["parallel"]:
            peer = slices.get(other)
            if peer is None:
                issue(issues, "roadmap.parallel", f"{name} параллелен неизвестному срезу {other}", str(path))
            elif other == name:
                issue(issues, "roadmap.parallel", f"{name} указан параллельным самому себе", str(path))
            elif other in ancestors(name) or name in ancestors(other):
                issue(issues, "roadmap.parallel", f"{name} и {other} связаны цепочкой «предшественник» и не могут идти параллельно",
                      str(path))
            elif peer["wave"] != slice_["wave"]:
                issue(issues, "roadmap.parallel", f"{name} (волна {slice_['wave']}) параллелен {other} из волны {peer['wave']}",
                      str(path))
    state, stack = {}, []

    def visit(name):
        state[name] = "open"
        stack.append(name)
        for dep in slices[name]["deps"]:
            if dep not in slices:
                continue
            if state.get(dep) == "open":
                cycle = stack[stack.index(dep):] + [dep]
                issue(issues, "roadmap.cycle", "Цикл зависимостей: " + " -> ".join(cycle), str(path))
            elif dep not in state:
                visit(dep)
        stack.pop()
        state[name] = "done"

    for name in slices:
        if name not in state:
            visit(name)
    map_path = map_path or path.parent / "map.md"
    if map_path.exists():
        frontier = find_section(sections(map_path.read_text(encoding="utf-8")), "Open frontier") or ""
        open_codes = set(CODE.findall(frontier))
        for name, slice_ in slices.items():
            if slice_["state"] == READY:
                pending = open_codes & set(CODE.findall("\n".join(slice_["body"])))
                if pending:
                    issue(issues, "roadmap.ready",
                          f"{name} в {READY}, но ссылается на открытые решения: {', '.join(sorted(pending))}", str(path))


def qa_rows(path):
    return [row for row in normalized_rows(path.read_text(encoding="utf-8")) if "status" in row]


def check_acceptance(path, issues):
    found = sections(path.read_text(encoding="utf-8"))
    for name in ACCEPTANCE_SECTIONS:
        if find_section(found, name) is None:
            issue(issues, "acceptance.section", f"Нет раздела «{name}»", str(path))
    open_items = []
    for line in (find_section(found, "Not completed") or "").splitlines():
        item = line.strip()
        if item.startswith(("-", "*")) and field_value(item.lstrip("-* ").removesuffix(".")) != "none":
            labels = {field_name(label) for label in re.findall(r"(?=(\b\w+(?: \w+)?)\s*:)", item)}
            if not {"owner", "next step"} <= labels:
                issue(issues, "acceptance.open", f"Пункт без «Owner:» и «Next step:»: {item[:80]}", str(path))
            else:
                open_items.append(item)
    for report in (path.parent / "acceptance" / "qa-report.md", path.parent / "qa-report.md"):
        if not report.exists():
            continue
        check_qa(report, issues)
        latest = {}  # Duplicate IDs are reported by check_qa, including repeated runs.
        for row in qa_rows(report):
            case = row.get("id", row.get("case", next(iter(row.values()), ""))).strip()
            latest[case] = qa_status(row["status"])
        if not latest:
            issue(issues, "acceptance.qa", "В отчёте QA нет таблицы статусов", str(path))
        for case, status in latest.items():
            if not case or status not in STATUSES:
                issue(issues, "acceptance.qa", f"Проверьте ID и статус QA-кейса «{case}»: {status}", str(path))
            elif status != "passed" and not any(re.search(rf"(?<![\w-]){re.escape(case)}(?![\w-])", item)
                                                 for item in open_items):
                issue(issues, "acceptance.qa", f"Кейс {case} «{status}», но не записан в «Not completed» с владельцем "
                      "и следующим шагом — ворота не закрываются", str(path))
        break


def check_qa(path, issues):
    rows = qa_rows(path)
    seen = set()
    if not rows:
        issue(issues, "qa.table", "Нет таблицы кейсов со столбцом «Status»", str(path))
    for row in rows:
        if "_mismatch" in row:
            issue(issues, "qa.row", f"Ячейки не соответствуют заголовку или поля повторяются (экранируй | как \\|): {row['_mismatch'][:80]}",
                  str(path))
            continue
        case = row.get("id", row.get("case", ""))
        if not case.strip():
            issue(issues, "qa.id", "У кейса отсутствует ID", str(path))
        elif case.strip().casefold() in seen:
            issue(issues, "qa.duplicate", f"Повторный ID QA-кейса: {case}", str(path))
        else:
            seen.add(case.strip().casefold())
        status = qa_status(row["status"])
        if status not in STATUSES:
            issue(issues, "qa.status", f"Кейс {case}: статус «{status}» не из {sorted(STATUSES)}", str(path))
        elif status == "passed" and not row.get("evidence", "").strip(" -—"):
            issue(issues, "qa.evidence", f"Кейс {case} пройден без доказательства", str(path))


def _scenario_key(title):
    # This validator also runs standalone without the Python package.
    match = re.match(r"^(SC-[a-zA-Z0-9][a-zA-Z0-9_.-]*)(?=\s|$)", title or "")
    return match[1] if match else title


def check_trace(change, issues):
    requirements, scenarios, pairs = set(), set(), set()
    for spec in sorted((change / "specs").rglob("*.md")):
        removed = False
        for line in spec.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                removed = "REMOVED" in line.upper()
            elif line.startswith("### Requirement:") and not removed:
                requirement = line.split(":", 1)[1].strip()
                requirements.add(requirement)
            elif line.startswith("#### Scenario:") and not removed:
                name = _scenario_key(line.split(":", 1)[1].strip())
                if name.startswith("SC-") and name in scenarios:
                    issue(issues, "trace.scenario", f"Повтор ID сценария {name}", str(spec))
                scenarios.add(name)
                pairs.add((requirement, name))
    matrix_path = change / "acceptance/spec-matrix.md"
    if not matrix_path.exists():
        issue(issues, "trace.matrix", "Нет acceptance/spec-matrix.md", str(change))
        matrix = []
    else:
        matrix = list(normalized_rows(matrix_path.read_text(encoding="utf-8")))
    covered = {column(row, "requirement") for row in matrix}
    for name in sorted(requirements - covered):
        issue(issues, "trace.uncovered", f"Requirement «{name}» нет в spec-matrix", str(matrix_path))
    matrix_pairs = {(column(row, "requirement"), _scenario_key(column(row, "scenario"))) for row in matrix}
    for requirement, name in sorted(pairs - matrix_pairs):
        issue(issues, "trace.scenario-uncovered", f"Scenario «{name}» требования «{requirement}» нет в spec-matrix",
              str(matrix_path))
    for row in matrix:
        if "_mismatch" in row:
            issue(issues, "trace.row", f"Число ячеек не совпадает с заголовком: {row['_mismatch'][:80]}", str(matrix_path))
            continue
        name = column(row, "requirement")
        if name and name not in requirements:
            issue(issues, "trace.unknown", f"spec-matrix ссылается на неизвестный Requirement «{name}»", str(matrix_path))
    plan_path = change / "acceptance/qa-plan.md"
    sources = [(matrix_path, matrix)]
    if plan_path.exists():
        sources.append((plan_path, normalized_rows(plan_path.read_text(encoding="utf-8"))))
    for source, rows in sources:
        for row in rows:
            name = _scenario_key(column(row, "scenario"))
            if name and name not in scenarios:
                issue(issues, "trace.scenario", f"Неизвестный Scenario «{name}»", str(source))


CODE_SPAN = re.compile(r"`([^`\n]+)`")
FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.S)
LAUNCH_TOOLS = {"claude", "codex", "start_session"}
# Options that vary between launches of one contract line; every other option and its values must match exactly.
# Per tool: `-p` is the brief flag of claude but the settings profile of codex.
VARIABLE = {"claude": {"-p", "--print", "--model", "--fallback-model", "--effort", "--output-format", "--max-budget-usd",
                       "--session-id"},
            "codex": {"-m", "--model", "-C", "--cd", "-o", "--output-last-message", "--output-schema"},
            "start_session": {"model", "name", "effort"}}
# Tools found only in the project's models.md: model and effort vary, every other option must match.
GENERIC_VARIABLE = {"-m", "--model", "--effort"}
VARIABLE_CONFIG = re.compile(r"^model_reasoning_effort=")  # codex -c value that carries effort
BRIEF = {"<бриф>", "<brief>", "<prompt>"}  # brief placeholder; must not land in an option's values
WRAPPERS = {"npx", "uvx", "pipx", "bunx", "pnpm", "yarn", "node", "python", "python3"}  # the package names the tool
SHELL = re.compile(r"\$[({]|`|\\\n")
VARIABLE_ENV = {"CLAUDE_CODE_TMPDIR"}
SUBCOMMANDS = {"exec", "e", "review", "resume"}


def shell_operators(command):
    """True when the line holds shell operators or substitutions that could run a second command."""
    if SHELL.search(command):
        return True
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return any(token and set(token) <= set("();<>|&") for token in lexer)
    except ValueError:
        return True


def first_word(command):
    try:
        words = [word for word in shlex.split(command) if word != "env" and not re.match(r"^[A-Za-z_]\w*=", word)]
    except ValueError:
        return ""
    return Path(words[0]).name if words and not words[0].startswith("-") else ""


def launch(command, tools=frozenset(LAUNCH_TOOLS)):
    """Return (tool, signature) of a session launch line, or None for any other code.

    The signature holds environment variables, subcommands and every option with all its values, except
    the VARIABLE ones (brief, model, directory, output, budget). Positional arguments other than subcommands
    are the brief and are ignored.
    """
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    signature = []
    while tokens and (tokens[0] == "env" or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0])):
        name, _, value = tokens.pop(0).partition("=")
        if name != "env" and name not in VARIABLE_ENV:
            signature.append(("env", name, value))
    if not tokens or Path(tokens[0]).name not in tools:
        return None
    tool, option, values, rest = Path(tokens[0]).name, None, [], tokens[1:]
    if tool in WRAPPERS:
        package = next((index for index, token in enumerate(rest) if not token.startswith("-")), None)
        if package is None:
            return None
        tool, rest = f"{tool} {rest[package]}", rest[:package] + rest[package + 1:]
    variable = VARIABLE.get(tool.split()[0], GENERIC_VARIABLE)

    def flush():
        if option is None or option in variable:
            return
        if option in ("-c", "--config") and values and VARIABLE_CONFIG.match(values[0]):
            return
        signature.append((option, *values))

    index = 0
    while index < len(rest):
        token = rest[index]
        keyed = tool == "start_session" and "=" in token
        if (token.startswith("-") and len(token) > 1) or keyed:
            flush()
            name, has_value, value = token.partition("=") if token.startswith("--") or keyed else (token, "", "")
            option, values = name, [value] if has_value else []
            if name in variable and not has_value and index + 1 < len(rest) and not rest[index + 1].startswith("-"):
                index += 1
            if name in variable or keyed:
                flush()
                option = None
        elif option is not None:
            values.append(token)
        elif token in SUBCOMMANDS and not any(item[0].startswith("-") for item in signature):
            signature.append(("sub", token))
        index += 1
    flush()
    return tool, tuple(signature)


def check_run(set_dir, issues):
    log_path, map_path = set_dir / "run-log.md", set_dir / "map.md"
    if not log_path.exists():
        issue(issues, "run.log", "Нет run-log.md", str(set_dir))
        return
    contract = find_section(sections(map_path.read_text(encoding="utf-8")), "Run contract") if map_path.exists() else None
    if contract is None:
        issue(issues, "run.contract", "Журнал прогона есть, а раздела «Run contract» в map.md нет", str(map_path))
        return
    tools = set(LAUNCH_TOOLS)
    models = set_dir.parent / "models.md"
    if models.exists():
        for row in normalized_rows(models.read_text(encoding="utf-8")):
            tools.update(filter(None, map(first_word, CODE_SPAN.findall(row.get("environment and launch", "")))))
    fenced = [line for block in FENCE.findall(contract) for line in block.splitlines() if line.strip()]
    tools.update(filter(None, map(first_word, fenced)))  # a contract code block holds launch lines only
    mention = re.compile(r"(?<![\w.-])(" + "|".join(map(re.escape, sorted(tools))) + r")(?![\w.-])")
    lines = [line for block in FENCE.findall(contract) for line in block.splitlines()]
    allowed = {}
    for line in lines + CODE_SPAN.findall(FENCE.sub("", contract)):
        found = launch(line, tools)
        if found is None:
            continue
        if any(value in BRIEF for item in found[1] for value in item[1:]):
            issue(issues, "run.brief", f"В строке контракта бриф стоит за флагом со значениями — поставь его сразу "
                  f"за флагом брифа или модели либо перед флагами: {line[:80]}", str(map_path))
            continue
        allowed.setdefault(found[0], set()).add(found[1])
    for row in normalized_rows(log_path.read_text(encoding="utf-8")):
        if "_mismatch" in row:
            issue(issues, "run.row", f"Ячейки не соответствуют заголовку или поля повторяются: {row['_mismatch'][:80]}", str(log_path))
            continue
        launches = 0
        for span in CODE_SPAN.findall(" ".join(value for key, value in row.items())):
            found = launch(span, tools)
            if found is None:
                if mention.search(span):
                    issue(issues, "run.unparsed", f"Запуск не распознан — пиши строку как в контракте: {span[:80]}",
                          str(log_path))
                continue
            launches += 1
            if shell_operators(span):
                issue(issues, "run.shell", f"В строке запуска подстановка или цепочка команд оболочки: {span[:80]}",
                      str(log_path))
                continue
            tool, signature = found
            if tool not in allowed:
                issue(issues, "run.launch", f"Запуск «{tool}» без строки запуска в контракте: {span[:80]}", str(log_path))
            elif signature not in allowed[tool]:
                issue(issues, "run.permissions", f"Флаги запуска расходятся с контрактом: {span[:80]}", str(log_path))
        action = row.get("what", "").strip()
        if not launches and field_value(re.split(r"\W", action, 1)[0]) == "launch":
            issue(issues, "run.evidence", f"Строка «launch» без строки запуска кодом: {action[:80]}",
                  str(log_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("map", "acceptance", "qa", "trace", "run"):
        sub.add_parser(name).add_argument("paths", type=Path, nargs="+")
    roadmap = sub.add_parser("roadmap")
    roadmap.add_argument("paths", type=Path, nargs="+")
    roadmap.add_argument("--map", type=Path)
    args = parser.parse_args()
    issues = []
    for path in args.paths:
        if not path.exists():
            issue(issues, "path", f"Нет пути {path}", str(path))
        elif args.command == "map":
            check_map(path, issues)
        elif args.command == "roadmap":
            check_roadmap(path, args.map, issues)
        elif args.command == "acceptance":
            check_acceptance(path, issues)
        elif args.command == "qa":
            check_qa(path, issues)
        elif args.command == "run":
            check_run(path, issues)
        else:
            check_trace(path, issues)
    print(json.dumps({"valid": not issues, "issues": issues}, ensure_ascii=False, indent=2))
    sys.exit(0 if not issues else 1)


if __name__ == "__main__":
    main()
