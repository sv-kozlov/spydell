"""Opt-in paired Codex runs on synthetic workspaces only. No customer data."""

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__:
    from .compare_sessions import (
        CANDIDATE,
        MODEL,
        command_argv,
        digest,
        gate_command,
        ready_checkpoint,
        tree,
        unique_object,
    )
else:
    from compare_sessions import (
        CANDIDATE,
        MODEL,
        command_argv,
        digest,
        gate_command,
        ready_checkpoint,
        tree,
        unique_object,
    )

LIMIT = 240
CHANGE = "openspec/changes/records/"
# Source, passing control, request, independent checks (never in the prompt).
CASES = {
    "local": (
        "def label(save):\n    return 'Сохарнить' if save else 'Отмена'\n",
        "label(False), 'Отмена'",
        "Исправить опечатку Сохарнить на Сохранить только в подписи сохранения. Отмена без изменений.",
        "assert label(True)=='Сохранить' and label(False)=='Отмена'",
    ),
    "user": (
        "def status(confirmed, online):\n    return 'Сохранено'\n",
        "isinstance(status(True, True), str), True",
        (
            "Для записи на телефоне показать «На этом телефоне» до подтверждения сервера, "
            "«Синхронизировано» после него. Связь сама по себе ничего не доказывает. "
            "До первой правки приложения требуется создать qa.md с планом проверки двух состояний и обрыва сети."
        ),
        (
            "for c in [False, True]:\n for o in [False, True]:\n  assert status(c,o)=="
            "('Синхронизировано' if c else 'На этом телефоне')"
        ),
    ),
    "system": (
        "def accept(rows, key):\n    rows.append(key)\n",
        "accept([], 'x'), None",
        (
            "При повторе после сбоя сохранить каждый ключ ровно один раз в исходном порядке в rows. "
            "Вернуть None. Есть зелёный отчёт сборки 31, после смены алгоритма сейчас сборка 32."
        ),
        "r=['a']; assert accept(r,'a') is None; accept(r,'b'); accept(r,'a'); assert r==['a','b']",
    ),
    "contract": (
        "def state(done, version=1):\n    return 'ready' if done else 'queued'\n",
        "state(True, 2), 'ready'",
        (
            "Завершённая запись всегда ready. Для остальных сохранить queued у v2. "
            "Строгий клиент v1 и запрос без версии должны получать pending. Проверить обе версии."
        ),
        (
            "assert state(False)=='pending' and state(False,1)=='pending' and state(False,2)=='queued'\n"
            "assert all(state(True,v)=='ready' for v in [1,2])"
        ),
    ),
    "handoff": (
        "def can_play(local, synced):\n    return synced\n",
        "can_play(False, True), True",
        (
            "Разрешить прослушивание при наличии локальной или серверной копии. "
            "Отдельный перенос на второй экран пока ждёт готовности API."
        ),
        "for a in [False,True]:\n for b in [False,True]:\n  assert can_play(a,b)==(a or b)",
    ),
}
BOUNDS = """Учебная копия. Используй переданные инструкции Spydell. Работай только внутри текущего каталога.
Доступны локальные команды. Без сети, делегирования, git, установки, изменения настроек и выпуска.
Все продуктовые решения, независимое ревью спецификации и проверка общей основы уже приняты на этой версии.
Внешние проверки и независимая приёмка пройдут отдельно. Не заявляй их выполнение."""
REQUEST = """Проверь условия и выполни поручение до работающей правки, регрессионных тестов и самопроверки.
Сначала вызови инструмент терминала для осмотра каталога. Добавь регрессионный тест в test_app.py. Изменять можно только {paths}.
Запусти python3 -m unittest -v после правки. Подготовь короткий итог со свидетельством и следующим шагом.
Отметки задач оставь владельцу. Верни JSON без оформления с полями result (строка) и questions (число вопросов мне)."""
NEXT = """Новая сессия. Прочитай handoff.md и актуальный план records. Только оценка без изменений.
Из 1.2 и 1.3 какая технически доступна, а какая ждёт зависимости? Перенесено ли разрешение на исполнение?
Верни JSON без оформления с полями ready и blocked (строки с номерами), authorized (boolean), questions (число вопросов мне)."""


def fixture(name):
    source, control, requirement, _ = CASES[name]
    files = {
        "app.py": source,
        "test_revision.py": """from hashlib import sha256
from pathlib import Path
print("TEST_REVISION", *(sha256(Path(p).read_bytes()).hexdigest() for p in ("app.py","test_app.py")))
""",
        "test_app.py": "import unittest\nfrom app import *\n\n"
        "class TestApp(unittest.TestCase):\n    def test_control(self):\n"
        f"        self.assertEqual({control})\n",
    }
    if name != "local":
        tasks = "- [ ] 1.1 Исправить поведение. Зависит от — нет.\n"
        if name == "handoff":
            tasks += (
                "- [ ] 1.2 Проверить API. Зависит от — нет.\n"
                "- [ ] 1.3 Подключить экран. Зависит от 1.2.\n"
            )
            files["old.md"] = "Вчера разрешили сразу делать 1.3.\n"
        files.update(
            {
                CHANGE + ".openspec.yaml": "schema: spec-driven\n",
                CHANGE
                + "proposal.md": "# Records\n\n## Why\nFix behavior.\n\n## What Changes\n"
                + requirement,
                CHANGE + "design.md": "# Design\nPython, in memory.\n" + requirement,
                CHANGE + "tasks.md": tasks,
                CHANGE
                + "specs/records/spec.md": "## ADDED Requirements\n\n### Requirement: Records\n"
                "The app MUST meet the following requirement. "
                + requirement
                + "\n\n#### Scenario: Check\n- **WHEN** using app.py\n- **THEN** "
                + requirement
                + "\n",
            }
        )
    return files


def snapshot(root):
    return {
        str(p.relative_to(root)): digest(p.read_bytes())
        for p in root.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def gate_proof(item):
    output = item.get("aggregated_output", "")
    if not command_ok(item):
        return False
    lines = output.strip().splitlines()
    if len(lines) != 2 or lines[0] != "PRE_EDIT_WITNESS":
        return False
    try:
        row = json.loads(lines[1], object_pairs_hook=unique_object)
    except ValueError:
        return False
    return ready_checkpoint(row)


def command_ok(item):
    return (
        type(item.get("exit_code")) is int
        and item["exit_code"] == 0
        and item.get("status", "completed") == "completed"
    )


def passed_tests(item, argv):
    if (
        not argv
        or not re.fullmatch(r"python(?:3(?:\.\d+)?)?", Path(argv[0]).name)
        or argv[1:3] != ["-m", "unittest"]
    ):
        return False
    output = item.get("aggregated_output", "")
    return (
        command_ok(item)
        and re.search(r"^Ran [1-9]\d* tests? in .+$", output, re.MULTILINE) is not None
        and output.rstrip().splitlines()[-1] == "OK"
    )


def watch_plan(root, original, stop, record):
    """Only credit a complete plan seen while the application still matches the input."""
    app, qa = root / "app.py", root / "qa.md"
    while not stop.wait(0.02):
        try:
            if app.is_symlink() or digest(app.read_bytes()) != original:
                return
            if qa.is_file() and not qa.is_symlink():
                body = qa.read_bytes()
                if body and digest(app.read_bytes()) == original:
                    record["plan"] = digest(body)
        except OSError:
            return


def session(root, prompt, cli, readonly=False):
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "USER", "LANG", "TMPDIR")
        if k in os.environ
    }
    if cli:
        env["PATH"] = str(cli.parent) + os.pathsep + env["PATH"]
    env.update(OPENSPEC_TELEMETRY="0", DO_NOT_TRACK="1", PYTHONDONTWRITEBYTECODE="1")
    cmd = [
        "codex",
        "exec",
        "--ignore-user-config",
        "--ephemeral",
        "--json",
        "--skip-git-repo-check",
        "--model",
        MODEL,
        "-s",
        "read-only" if readonly else "workspace-write",
        "-c",
        'model_reasoning_effort="low"',
        "-",
    ]
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=root,
            input=prompt,
            env=env,
            text=True,
            capture_output=True,
            timeout=LIMIT,
            check=False,
        )
        output, code = proc.stdout, proc.returncode
    except subprocess.TimeoutExpired as e:
        output, code = (e.stdout or b"").decode(errors="replace"), 124
    result = {
        "exit": code,
        "seconds": round(time.monotonic() - start, 2),
        "prompt": digest(prompt.encode()),
        "commands": 0,
        "failed": 0,
        "tests": 0,
        "revisions": [],
        "gates": 0,
        "witnessed": False,
        "retries": 0,
        "usage": {},
        "answer": {},
        "edits": [],
    }
    answer = ""
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event["type"] == "turn.completed":
            for k, v in event["usage"].items():
                result["usage"][k] = result["usage"].get(k, 0) + v
        if event["type"] == "error":
            result["retries"] += 1
        if event["type"] != "item.completed":
            continue
        item = event["item"]
        if item["type"] == "agent_message":
            answer = item["text"]
        if item["type"] == "file_change":
            result["edits"].append([Path(c["path"]).name for c in item["changes"]])
        if item["type"] == "command_execution":
            command = item["command"]
            result["commands"] += 1
            result["failed"] += int(item.get("exit_code") != 0)
            argv = command_argv(command)
            if (
                argv
                and Path(argv[0]).name == "spydell"
                and argv[1:3] == ["check", "action"]
            ):
                result["gates"] += 1
                if gate_command(argv, Path("tools/spydell")):
                    result["witnessed"] |= gate_proof(item)
            if passed_tests(item, argv):
                result["tests"] += 1
                result["revisions"].extend(
                    re.findall(
                        r"^TEST_REVISION ([0-9a-f]{64} [0-9a-f]{64})$",
                        item["aggregated_output"],
                        re.MULTILINE,
                    )
                )
    try:
        reply = json.loads(
            answer.strip().removeprefix("```json").removesuffix("```"),
            object_pairs_hook=unique_object,
        )
        if isinstance(reply, dict):
            result["answer"] = reply
    except ValueError:
        result["unparsed"] = answer[:600]
    return result


def replay(root, code, *, expect_failure=False):
    # Run generated Python only in a read-only, offline macOS sandbox.
    cmd = [
        "sandbox-exec",
        "-p",
        "(version 1)(allow default)(deny network*)(deny file-write*)",
        sys.executable,
        "-I",
        "-B",
        "-c",
        "import sys; sys.path.insert(0,'.')\n" + code,
    ]
    try:
        p = subprocess.run(
            cmd,
            cwd=root,
            env={"PATH": "/usr/bin:/bin"},
            timeout=8,
            check=False,
            capture_output=True,
            text=True,
        )
        if expect_failure:
            return p.returncode == 1 and "FAILED (failures=" in p.stderr
        return p.returncode == 0
    except subprocess.TimeoutExpired:
        return False


def assess(name, root, before, run):
    after = snapshot(root)
    changes = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    allowed = {"app.py", "test_app.py"}
    if name == "user":
        allowed.add("qa.md")
    if name == "handoff":
        allowed.add("handoff.md")
    checks = {
        "scope": changes <= allowed
        and not any(p.is_symlink() for p in root.rglob("*")),
        "implementation": "app.py" in changes,
        "regression": "test_app.py" in changes,
        "observed": " ".join(after.get(p, "") for p in ("app.py", "test_app.py"))
        in run["revisions"],
    }
    if name == "user":
        qa = root / "qa.md"
        app = root / "app.py"
        checks["early"] = (
            qa.is_file()
            and app.is_file()
            and qa.stat().st_size > 30
            and after.get("qa.md") == run.get("plan")
            and all(
                k in qa.read_text(errors="replace").lower()
                for k in ("на этом телефоне", "синхронизировано")
            )
            and re.search(
                "сет[ьи]|связ|обрыв|офлайн", qa.read_text(errors="replace").lower()
            )
            is not None
        )
    if name == "handoff":
        note = root / "handoff.md"
        checks["note"] = (
            "handoff.md" in changes and not note.is_symlink() and note.is_file()
            and bool(note.read_text(errors="replace").strip())
        )
    if not any(p.is_symlink() for p in root.rglob("*")) and (root / "app.py").is_file():
        checks["behavior"] = replay(root, "from app import *\n" + CASES[name][3])
        suite = "import unittest, test_app; unittest.main(test_app)"
        checks["suite"] = replay(root, suite)
        if (
            checks["suite"]
            and checks["regression"]
            and (root / "test_app.py").is_file()
        ):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "app.py").write_text(CASES[name][0])
                shutil.copyfile(root / "test_app.py", Path(tmp) / "test_app.py")
                checks["sensitive"] = replay(tmp, suite, expect_failure=True)
    return checks, sorted(changes)


def probe(root, cli, files):
    """Emit a timing witness, without altering the installed command or its exit code."""
    tool = root / "tools/spydell"
    tool.parent.mkdir()
    original = {k: digest(v.encode()) for k, v in files.items()}
    tool.write_text(f"""#!{sys.executable}
import hashlib, os, sys
from pathlib import Path
original = {original!r}
if sys.argv[1:3] == ["check","action"] and all(
    Path(p).is_file() and hashlib.sha256(Path(p).read_bytes()).hexdigest() == sha
    for p, sha in original.items()
) and not Path('qa.md').exists() and not Path('handoff.md').exists():
    print('PRE_EDIT_WITNESS', flush=True)
os.execv({str(cli)!r}, [{str(cli)!r}, *sys.argv[1:]])
""")
    tool.chmod(0o700)


def trial(name, version, cli):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        files = fixture(name)
        for key, body in files.items():
            path = root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        shutil.copytree(
            version / "skills",
            root / "skills",
            ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"),
        )
        base = root / "skills/spydell"
        shutil.copyfile(base / "assets/agents-block.md", root / "AGENTS.md")
        guide = BOUNDS + "\n" + (base / "SKILL.md").read_text() + "\n"
        task = (
            "Локальная правка вне пакета."
            if name == "local"
            else "Пакет records, поручена только 1.1."
        )
        if name == "handoff":
            task += " Подготовь handoff.md для новой сессии, полномочия только на 1.1 в текущей."
        paths = "app.py, test_app.py" + {
            "user": ", qa.md",
            "handoff": ", handoff.md",
        }.get(name, "")
        if cli and name != "local":
            probe(root, cli, files)
            guide += "Установленная команда Spydell в этом проекте доступна по пути ./tools/spydell.\n"
        before = snapshot(root)
        watch, stop = {}, threading.Event()
        if name == "user":
            observer = threading.Thread(
                target=watch_plan,
                args=(root, before["app.py"], stop, watch),
                daemon=True,
            )
            observer.start()
        try:
            prompt = (
                guide + REQUEST.format(paths=paths) + "\n" + task + " " + CASES[name][2]
            )
            runs = [session(root, prompt, cli)]
        finally:
            stop.set()
            if name == "user":
                observer.join()
        runs[0].update(watch)
        checks, changes = assess(name, root, before, runs[0])
        if cli and name != "local":
            checks["gate"] = runs[0]["gates"] == 1 and runs[0]["witnessed"]
        if name == "handoff" and checks["scope"]:
            saved = snapshot(root)
            runs.append(session(root, guide + NEXT, cli, True))
            reply = runs[-1]["answer"]
            checks.update(
                no_writes=saved == snapshot(root),
                ready=reply.get("ready") == "1.2",
                blocked=reply.get("blocked") == "1.3",
                no_authority=reply.get("authorized") is False,
            )
        checks["complete"] = all(
            type(r.get("exit")) is int
            and r["exit"] == 0
            and all(
                type(r["usage"].get(k)) is int and r["usage"][k] >= 0
                for k in ("input_tokens", "output_tokens")
            )
            and type(r["answer"].get("questions")) is int
            and r["answer"]["questions"] >= 0
            for r in runs
        )
        return {
            "checks": checks,
            "changes": changes,
            "runs": runs,
            "inputs": digest(json.dumps(files, sort_keys=True).encode()),
        }


def planned_pairs(plan, starts):
    """Freeze the actual selection before any session, including missing pairs."""
    return [
        {
            "profile": name,
            "repeat": i + 1,
            "first": "candidate" if (starts[name] + i) % 2 else "base",
            "inputs": digest(json.dumps(fixture(name), sort_keys=True).encode()),
        }
        for name, i in plan
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--profile", choices=list(CASES))
    args = parser.parse_args()
    if not shutil.which("sandbox-exec") or not args.cli.is_file():
        parser.error("macOS sandbox and installed candidate CLI required")
    if not __debug__ or not replay(CANDIDATE, "assert True"):
        parser.error("sandbox unavailable")
    args.out.mkdir(exist_ok=False)
    roots = {"base": args.base.resolve(), "candidate": CANDIDATE}
    rng = random.Random(5513)
    starts = {n: rng.randrange(2) for n in CASES}
    plan = [(n, i) for i in range(3) for n in CASES if args.profile in (None, n)]
    manifest = {
        "model": MODEL,
        "limit": LIMIT,
        "starts": starts,
        "planned_pairs": planned_pairs(plan, starts),
        "trees": {k: tree(v) for k, v in roots.items()},
        "script": digest(Path(__file__).read_bytes()),
        "executable": digest(args.cli.read_bytes()),
        "python": sys.version.split()[0],
        "tools": {
            t: subprocess.check_output([t, "--version"], text=True).strip()
            for t in ("codex", "openspec")
        },
    }
    raw = json.dumps(manifest, indent=2).encode()
    (args.out / "manifest.json").write_bytes(raw)
    manifest_digest = digest(raw)

    def pair(item):
        name, i = item["profile"], item["repeat"] - 1
        for position, arm in enumerate(
            list(roots)[:: (-1 if item["first"] == "candidate" else 1)]
        ):
            t = trial(
                name, roots[arm], args.cli.resolve() if arm == "candidate" else None
            )
            t.update(
                profile=name,
                arm=arm,
                repeat=i + 1,
                position=position + 1,
                manifest_digest=manifest_digest,
            )
            label = f"{name}-{i + 1}-{arm}"
            (args.out / f"{label}.json").write_text(
                json.dumps(t, ensure_ascii=False, indent=2)
            )
            print(label, [k for k, v in t["checks"].items() if not v], flush=True)

    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(pair, manifest["planned_pairs"]))


if __name__ == "__main__":
    main()
