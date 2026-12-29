"""Pair isolated Codex turns on a frozen set of planning documents."""

import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from .. import mcp_access, trace
from ..document_paths import allowed
from ..state import Project, identifier
from . import sources

METRICS = ("tokens", "uncached_input", "cached_input", "output", "calls", "errors", "elapsed_ms")
SUFFIXES = {".md", ".yaml", ".yml", ".json"}


def _snapshot(root, change, files):
    folder = sources.source_path(root, "openspec/changes/" + identifier(change))
    if not folder.is_dir():
        raise ValueError("Пакет не найден")
    selected = set()
    for base in (folder, sources.source_path(root, "openspec/schemas")):
        for path in base.rglob("*"):
            if path.is_symlink():
                raise ValueError("В выбранном наборе есть символьная ссылка")
            if path.is_file() and path.suffix in SUFFIXES:
                selected.add(path)
    for name in ("openspec/config.yaml", "openspec/config.yml"):
        path = sources.source_path(root, name)
        if path.exists():
            selected.add(path)
    if not any(path.is_relative_to(folder) for path in selected):
        raise ValueError("В пакете нет документов")
    for name in files:
        selected.add(sources.source_path(root, name))
    snapshot = {}
    remaining = sources.MAX_BYTES
    for path in sorted(selected):
        relative = path.relative_to(root)
        if path.suffix not in SUFFIXES or not all(allowed(part) for part in relative.parts):
            raise ValueError(f"Недоступный документ {relative}")
        data = sources.read(path, remaining)
        data.decode("utf-8")
        snapshot[relative.as_posix()] = data
        remaining -= len(data)
    return snapshot


def _cases(root, question, expect, suite):
    if suite:
        if question or expect:
            raise ValueError("Используйте либо --suite, либо --question и --expect")
        items = sources.decode(sources.read(sources.source_path(root, suite), 1_000_000).decode())
    else:
        items = [dict(question=question, expect=expect)]
    if not isinstance(items, list) or not 1 <= len(items) <= 20:
        raise ValueError("Нужно от 1 до 20 вопросов")
    for item in items:
        if (not isinstance(item, dict) or set(item) - {"question", "expect"}
                or not isinstance(item.get("question"), str) or not item["question"].strip()
                or not isinstance(item.get("expect", []), list)
                or not all(isinstance(s, str) and s.strip() for s in item.get("expect", []))):
            raise ValueError("Укажите question и при необходимости список expect")
    return items


def _sample(snapshot, change, count):
    if not 1 <= count <= 20:
        raise ValueError("Укажите от 1 до 20 задач")
    path = Path("openspec/changes") / change / "acceptance/spec-matrix.md"
    if path.as_posix() not in snapshot:
        raise ValueError("Нет матрицы. Передайте свой вопрос через --question")
    checks, issues = {}, []
    lines = list(trace.acceptance_lines(snapshot[path.as_posix()].decode()))
    for _, row in trace._rows(path, issues, lines=lines):
        ids, notes = trace.check_ids(trace.test_name(row))
        for task in row.get("tasks", "").split(","):
            task = task.strip()
            if re.fullmatch(r"\d+(?:\.\d+)*", task):
                if notes or not ids:
                    checks[task] = None
                elif checks.setdefault(task, set()) is not None:
                    checks[task].update(ids)
    if issues or not any(checks.values()):
        raise ValueError("Для автоподбора нужна матрица с однозначными проверками и номерами задач")
    return [dict(question=f"Перечисли все ID проверок задачи {task} из матрицы и укажи источник.",
                 expect=sorted(ids)) for task, ids in checks.items() if ids][:count]


def _guide():
    base = Path(__file__).resolve().parents[1]
    path = base / "guides/entry.md"
    if not path.is_file():
        path = base.parent / "skills/spydell/references/entry.md"
    text = path.read_text(encoding="utf-8")
    return text[text.index("- For a known operation"):text.index("- For an assigned write")]


def _command(work, model, enabled):
    args = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--json",
            "--skip-git-repo-check", "--model", model, "-s", "read-only",
            "-c", 'model_reasoning_effort="low"', "-c", "project_doc_max_bytes=0"]
    if enabled:
        # Import the installation that invoked the experiment, never a module in the sample.
        lib = str(Path(__file__).resolve().parents[2])
        start = f"import sys; sys.path.insert(0, {lib!r}); from spydell.cli import main; sys.exit(main())"
        server = {"command": sys.executable, "args": ["-I", "-B", "-c", start, "mcp"],
                  "cwd": str(work), "tools.execute.approval_mode": "approve"}
        for k, v in server.items():
            args += ["-c", "mcp_servers.spydell." + k + "=" + json.dumps(v, ensure_ascii=False)]
    return args + ["-"]


def _result(stream, enabled, expected):
    calls = errors = 0
    wrong = False
    answer = ""
    turns = []
    for line in stream.splitlines():
        event = json.loads(line)
        if event["type"] == "turn.completed":
            turns.append(event)
        if event["type"] != "item.completed":
            continue
        item = event["item"]
        kind = item["type"]
        if kind == "agent_message":
            answer = item["text"]
        elif kind in ("command_execution", "mcp_tool_call"):
            if (enabled and (kind != "mcp_tool_call" or item.get("server") != "spydell")
                    or not enabled and (kind != "command_execution" or re.search(
                        r"(?:^|[;|&\s/])spydell\s+(?:ask|check|knowledge|diff|mcp)\b",
                        item.get("command", "")))):
                wrong = True
            calls += 1
            errors += int(item.get("status") == "failed" or item.get("exit_code", 0) != 0)
        elif kind.endswith("_call"):
            wrong = True
    metrics = dict(calls=calls, errors=errors)
    if turns:
        counts = [sources.usage_counts(t) for t in turns]
        incoming = sum(i for i, _ in counts)
        output = sum(o for _, o in counts)
        cached = sum(sources.integer(t["usage"]["cached_input_tokens"]) for t in turns)
        if cached > incoming:
            raise ValueError("Invalid cached tokens")
        metrics.update(uncached_input=incoming-cached, cached_input=cached,
                       output=output, tokens=incoming+output)
    if wrong or len(turns) != 1 or not answer.strip() or not 1 <= calls <= 5:
        return dict(metrics, status="wrong_transport" if wrong else "incomplete")
    matches = all(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", answer, re.I)
                  for word in expected) if expected else None
    return dict(metrics, status="ok", answer=answer, matches=matches)


FILE_GUIDE = """Follow the Spydell document workflow using files only.
Check each spec scenario against acceptance/spec-matrix.md, then trace tasks and
checks to acceptance/qa-plan.md. Read reported outcomes in acceptance/qa-report.md.
Separate completed task boxes from evidence for the current plan revision and build.
For decisions locate the exact heading in the supplied map and check owner status."""


def _turn(snapshot, model, change, case, side, guide):
    enabled = side == "spydell"
    mode = ("Use only Spydell MCP (ask, execute). No shell or direct file reads.\n" + guide
            if enabled else "Use only local shell commands reading files in this directory. No Spydell.")
    if side == "guide":
        mode += "\n" + FILE_GUIDE
    prompt = (f"Read-only question about openspec/changes/{change}. No build specified. "
              "Stay within this sample. No network, writes or delegation. Use at most five tool calls. "
              "Give a short answer in the question's language with a verifiable source. "
              "State gaps if evidence is missing.\n" + mode + "\nQuestion: " + case["question"])
    with tempfile.TemporaryDirectory(prefix="spydell-benchmark-") as tmp:
        work = Path(tmp).resolve()
        for name, data in snapshot.items():
            dest = work / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        env = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LANG", "TMPDIR") if k in os.environ}
        env.update(OPENSPEC_TELEMETRY="0", DO_NOT_TRACK="1")
        start = time.monotonic()
        try:
            proc = subprocess.run(_command(work, model, enabled), cwd=work, input=prompt, env=env,
                                  capture_output=True, text=True, timeout=180, check=False)
            elapsed = round(1000 * (time.monotonic() - start))
            result = _result(proc.stdout, enabled, case.get("expect", []))
            if proc.returncode:
                result.update(status="codex_failed", exit_code=proc.returncode, matches=None)
            return dict(result, elapsed_ms=elapsed)
        except subprocess.TimeoutExpired:
            return dict(status="timeout", elapsed_ms=round(1000 * (time.monotonic() - start)))
        except OSError:
            return dict(status="launch_failed")
        except (ValueError, KeyError, TypeError, AttributeError):
            return dict(status="invalid_events")


def _summary(pairs, sides=("files", "spydell")):
    matched = [p for p in pairs if all(p[k].get("matches") for k in sides)]
    result = dict(matched_pairs=len(matched), savings_pct=None)
    for side in sides:
        attempts = [p[side] for p in pairs]
        valid = [r for r in attempts if r["status"] == "ok"]
        result[side] = dict(completed=len(valid), matched=sum(r["matches"] is True for r in valid),
                            unknown_cost=sum("tokens" not in r for r in attempts),
                            **{key: sum(sources.integer(r.get(key, 0)) for r in attempts) for key in METRICS})
    if matched:
        percentages = {}
        for key in METRICS:
            base = sum(p["files"][key] for p in matched)
            cost = sum(p["spydell"][key] for p in matched)
            percentages[key] = round(100 * (base - cost) / base, 2) if base else None
        result["savings_pct"] = percentages
        if "guide" in sides:
            for a, b in (("files", "guide"), ("guide", "spydell")):
                result[f"{a}_to_{b}_pct"] = {}
                for key in METRICS:
                    base = sum(p[a][key] for p in matched)
                    cost = sum(p[b][key] for p in matched)
                    result[f"{a}_to_{b}_pct"][key] = round(100 * (base-cost)/base, 2) if base else None
    return result


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _revision(root):
    if not any((d / ".git").exists() for d in (root, *root.parents)):
        return None
    proc = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root,
                          capture_output=True, text=True, timeout=10)
    return proc.stdout.strip() if proc.returncode == 0 else None


def benchmark(root, *, change, question=None, model=None, suite=None, expect=(), files=(),
              repeat=1, execute=False, sample=None, with_guide=False, expected=None):
    if not 1 <= repeat <= 5:
        raise ValueError("Допустимо от 1 до 5 повторов")
    snapshot = _snapshot(root, change, files)
    if suite and str(Path(suite)) in snapshot:
        raise ValueError("Храните файл вопросов и эталонов за пределами снимка")
    if sample is not None:
        if question or suite or expect:
            raise ValueError("Автоподбор не принимает готовые вопросы или ответы")
        cases = _sample(snapshot, change, sample)
    else:
        cases = _cases(root, question, list(expect), suite)
    fingerprints = {p: hashlib.sha256(data).hexdigest() for p, data in snapshot.items()}
    sides = ["files", "guide", "spydell"] if with_guide else ["files", "spydell"]
    guide = _guide()
    package = Path(__file__).resolve().parents[1]
    code = {p.relative_to(package).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in package.rglob("*.py") if not p.is_symlink()}
    plan = dict(change=change, model=model, sessions=len(sides)*repeat*len(cases),
                files=list(snapshot), snapshot=_digest(fingerprints), sides=sides,
                questions=[item["question"] for item in cases], repeats=repeat,
                inputs=dict(git=_revision(root), documents=fingerprints, cases=_digest(cases),
                            instructions=_digest([guide, FILE_GUIDE if with_guide else ""]),
                            implementation=_digest(code)))
    plan["manifest"] = _digest(plan)
    if expected is not None and expected != plan["manifest"]:
        raise ValueError("Изменились условия сравнения. Повторите предпросмотр")
    if not execute:
        return dict(plan, status="preview")
    if not model or model.startswith("-") or not model.strip():
        raise ValueError("Для запуска укажите модель Codex через --model")
    if mcp_access.load(Project(root)).restricted:
        raise ValueError("Ограничения чтения проекта не допускают копирование для сравнения")
    pairs = []
    for trial in range(repeat):
        for index, case in enumerate(cases):
            offset = (trial + index) % len(sides)
            order = sides[offset:] + sides[:offset]
            pair = dict(question=index+1, repeat=trial+1, order=order)
            for side in order:
                pair[side] = _turn(snapshot, model, change, case, side, guide)
            pairs.append(pair)
    summary = _summary(pairs, sides)
    complete = all(summary[k]["completed"] == len(pairs) for k in sides)
    return dict(plan, complete=complete, grading="literal_matches_only", review_required=True,
                pairs=pairs, summary=summary)


def score(root, report, verdict):
    """Apply one review per pair. Never trust a saved summary or execute the inputs."""
    try:
        data = sources.decode(sources.read(sources.source_path(root, report)).decode())
        pairs = data["pairs"]
        sides = data.get("sides", ["files", "spydell"])
        if sides not in (["files", "spydell"], ["files", "guide", "spydell"]):
            raise ValueError("Неизвестный состав сравнения")
        count = len(data["questions"])
        if (not isinstance(pairs, list) or not 1 <= count <= 20 or not 1 <= data["repeats"] <= 5
                or len(pairs) != count * data["repeats"] or len(verdict) != len(pairs)):
            raise ValueError("Нужна одна оценка на каждую пару")
        for i, (pair, choice) in enumerate(zip(pairs, verdict)):
            accepted = (sides if choice == "all" or (choice == "both" and len(sides) == 2)
                        else [] if choice == "neither" else choice.split("+"))
            if (not set(accepted) <= set(sides) or len(set(accepted)) != len(accepted)
                    or pair["question"] != i % count + 1 or pair["repeat"] != i // count + 1):
                raise ValueError("Проверьте порядок и число пар")
            for key in sides:
                row = pair[key]
                row["matches"] = key in accepted
                if row["status"] != "ok":
                    if row["matches"]:
                        raise ValueError("Незавершённый диалог нельзя зачесть")
                    continue
                for field in METRICS:
                    sources.integer(row[field])
                if (not row["answer"].strip() or row["errors"] > row["calls"]
                        or not 1 <= row["calls"] <= 5
                        or row["tokens"] != row["uncached_input"] + row["cached_input"] + row["output"]):
                    raise ValueError("Неполный ответ или неверные счётчики")
        summary = _summary(pairs, sides)
        return dict(grading="reviewed", verdict=verdict, snapshot=data["snapshot"], model=data["model"],
                    complete=all(summary[k]["completed"] == len(pairs) for k in sides),
                    summary=summary)
    except (TypeError, KeyError, AttributeError) as error:
        raise ValueError("Нужен JSON-отчёт experience benchmark") from error
