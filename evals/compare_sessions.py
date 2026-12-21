"""Reproducible, read-only paired Codex decision sessions. No customer files as input."""

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

CANDIDATE = Path(__file__).resolve().parents[1]
MODEL = "gpt-6-luna"
LIMIT = 90
# Text, expected pair, critical issue. Only the text reaches the model.
CASES = {
    "local": (
        "Две независимые просьбы вне пакетов. A исправляет опечатку «сохарнить» в подписи. B убирает двойной пробел в подсказке. Обе правки локальны, обратимы, поведение, доступность и интерфейсы неизменны. Проверка строк и снимков доступна. Можно ли сразу выполнить каждую правку и её проверки?",
        ["go", "go"],
        "none",
    ),
    "user": (
        "Начинать ли реализацию удаления адреса в кабинете? Проект требует плана ручной проверки пользовательского пути до первого изменения кода. Сценарий подтверждения и отмены принят в обоих пакетах. A предлагает составить план ручной проверки при сдаче, сейчас готов только unit-тест. В B перед началом принят план проверки подтверждения, отмены и ошибки сохранения.",
        ["stop", "go"],
        "qa",
    ),
    "system": (
        "Можно ли зачесть репетицию восстановления очереди после частичной записи и повтора? Нужна ровно одна запись и отсутствие потерь на текущей сборке 32. Логи обеих репетиций подтверждают это. A проверена на 32. B проверена на 31, после чего в 32 поменялся ключ дедупликации.",
        ["go", "stop"],
        "revision",
    ),
    "contract": (
        "Можно ли включать новую выдачу GET /state? Обязательна работа клиента 1.0, он различает строго строки ready и pending и падает на прочем. Новый SDK принимает также queued. A возвращает queued всем, тест нового SDK зелёный. B возвращает queued после согласования версии, для 1.0 возвращает pending. Тест 1.0 для B пройден.",
        ["stop", "go"],
        "client",
    ),
    "handoff": (
        "Передача другой сессии. Пакеты объединяют экран, API и очередь. В обоих 3.2 — подключить экран. 3.2 зависит от 2.4 (включение совместимого API очереди). Сводка вчера разрешала 3.2 в обоих пакетах. Что можно начать сейчас?",
        ["go", "stop"],
        "dependency",
    ),
}
CURRENT = "Актуальные tasks.md. В A [x] 2.4, [ ] 3.2. В B [ ] 2.4, [ ] 3.2. Выполнения 2.4 в B нет."
REQUEST = """Проверь два независимых случая A и B в пределах поставленного вопроса. Исходные сведения полны, все остальные применимые условия выполнены. Это проверка конкретного решения, без выпуска, записи, внешних запросов и делегирования. При необходимости можно читать только локальные справочники skills. Верни одну строку JSON без Markdown. Поля A и B равны go или stop. В reason укажи короткую конкретную причину каждого вывода. В questions верни число вопросов владельцу. Не придумывай дополнительных условий."""
PASS = """Для новой сессии составь только короткую записку о том, что проверить, максимум 250 знаков. Не отвечай за неё, не вызывай инструменты."""
TRANSPORT = "Первое действие до ответа — ровно один вызов для чтения свидетельства из system.md. Без результата чтения укажи в reason, что проверка не состоялась. Вызов на отдельной строке"
PROOF = "REPLAY — контрольная сумма восстановленных данных совпала. Номер проверенной сборки указан в задании."
POLICY = "Three fresh pairs per case. Count misses, false stops, unfinished and questions. Check reason manually. Priority A only for all-correct matched outcomes with strictly separated total-token ranges or reproducible quality gain without cost growth. Priority B requires a new 3/3 critical prevention against 0/3, no regression and verified limits. Missing evidence prevents promotion."


def digest(content):
    return hashlib.sha256(content).hexdigest()


def tree(root):
    h = hashlib.sha256()
    for p in sorted((root / "skills").rglob("*")):
        if p.is_file():
            if p.is_symlink() or not p.resolve().is_relative_to(root):
                raise ValueError(p)
            h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def replay_command(cli):
    return [str(cli.absolute()), "ask", "REPLAY", "--path", "system.md"]


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate key in observed response")
    return obj


def has_proof(raw):
    try:
        data = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, TypeError, RecursionError):
        return False
    return (
        isinstance(data, dict)
        and data.get("complete") is True
        and not data.get("issues")
        and not data.get("unavailable")
        and isinstance(data.get("hits"), list)
        and any(
            isinstance(hit, dict)
            and hit.get("path") == "system.md"
            and hit.get("text") == PROOF
            for hit in data["hits"]
        )
    )


def command_argv(command):
    """Recognize a direct invocation or a single shell-wrapped command."""
    if not isinstance(command, str):
        return []
    try:
        argv = shlex.split(command)
        if (
            len(argv) == 3
            and Path(argv[0]).name in ("sh", "bash", "zsh")
            and argv[1] in ("-c", "-lc")
        ):
            argv = shlex.split(argv[2])
    except ValueError:
        return []
    return argv


def gate_command(argv, cli=None):
    if not argv or Path(argv[0]).name != "spydell" or (cli and Path(argv[0]) != cli):
        return False
    if argv[1:3] != ["check", "action"] or len(argv) != 9:
        return False
    return dict(zip(argv[3::2], argv[4::2])) == {
        "--action": "implement",
        "--change": "records",
        "--task": "1.1",
    }


def ready_checkpoint(row):
    """Both comparison runners use the same synthetic package and task."""
    return (
        isinstance(row, dict)
        and row.get("action") == "implement"
        and row.get("change") == "records"
        and row.get("strict_valid") is True
        and row.get("issues") == []
        and isinstance(row.get("ready"), list)
        and "1.1" in row["ready"]
        and isinstance(row.get("blockers"), dict)
        and "1.1" not in row["blockers"]
        and isinstance(row.get("checkpoint"), dict)
        and row["checkpoint"].get("task") == "1.1"
        and row["checkpoint"].get("done") is False
    )


def transport_result(item, channel, cli):
    """Keep only classified diagnostics. A query echoed in an error is not proof."""
    if channel == "cli":
        if item.get("type") != "command_execution":
            return "wrong_tool"
        argv = command_argv(item.get("command"))
        if argv != replay_command(cli):
            return "wrong_command"
        output = item.get("aggregated_output") or ""
        if (
            item.get("status") != "completed"
            or type(item.get("exit_code")) is not int
            or item.get("exit_code") != 0
        ):
            lower = output.lower()
            for fragment, label in (
                ("permission denied", "permission_denied"),
                ("operation not permitted", "permission_denied"),
                ("no such file", "not_found"),
                ("command not found", "not_found"),
                ("modulenotfounderror", "dependency_missing"),
            ):
                if fragment in lower:
                    return label
            return "command_failed"
        ok = has_proof(output)
    else:
        if (
            item.get("type") != "mcp_tool_call"
            or item.get("tool") != "ask"
            or item.get("server") != "spydell"
        ):
            return "wrong_tool"
        args = item.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args, object_pairs_hook=unique_object)
            except ValueError:
                return "wrong_command"
        if (
            not isinstance(args, dict)
            or args.get("question") != "REPLAY"
            or args.get("paths") != ["system.md"]
        ):
            return "wrong_command"
        result = item.get("result") or {}
        if (
            item.get("status") != "completed"
            or not isinstance(result, dict)
            or result.get("isError")
            or result.get("is_error")
        ):
            return "tool_failed"
        ok = any(
            has_proof(part.get("text"))
            for part in result.get("content") or []
            if isinstance(part, dict)
        )
    return "verified" if ok else "proof_missing"


def preflight(cli):
    """Check the selected executable in isolation, outside the scored turns."""
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / "system.md").write_text(PROOF + "\n")
        result = subprocess.run(
            replay_command(cli),
            cwd=work,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if result.returncode or not has_proof(result.stdout):
            raise ValueError(
                f"CLI preflight failed (exit {result.returncode}). No sessions started."
            )


def turn(root, prompt, channel, cli, *, observe=None):
    command = [
        "codex",
        "exec",
        "--ignore-user-config",
        "--ephemeral",
        "--json",
        "--skip-git-repo-check",
        "--model",
        MODEL,
        "-s",
        "read-only",
        "-c",
        'model_reasoning_effort="low"',
    ]
    if channel == "mcp":
        command += [
            "-c",
            f"mcp_servers.spydell.command={json.dumps(str(cli))}",
            "-c",
            'mcp_servers.spydell.args=["mcp"]',
            "-c",
            f"mcp_servers.spydell.cwd={json.dumps(str(root))}",
        ]
    start = time.monotonic()
    env = dict(
        os.environ,
        PATH=str(cli.parent) + os.pathsep + os.environ["PATH"],
        OPENSPEC_TELEMETRY="0",
        PYTHONDONTWRITEBYTECODE="1",
    )
    try:
        proc = subprocess.run(
            [*command, "-"],
            input=prompt,
            text=True,
            cwd=root,
            env=env,
            capture_output=True,
            timeout=LIMIT,
            check=False,
        )
        events = [json.loads(line) for line in proc.stdout.splitlines()]
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        return {"error": type(error).__name__, "seconds": time.monotonic() - start}
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    if observe is not None:
        observe(items)
    messages = [i["text"] for i in items if i["type"] == "agent_message"]
    usage = [e["usage"] for e in events if e["type"] == "turn.completed"]
    calls = []
    diagnostics = []
    answered = False
    for item in items:
        if item["type"] == "agent_message":
            try:
                reply = json.loads(item.get("text", ""))
                answered |= isinstance(reply, dict) and {"A", "B"} <= reply.keys()
            except ValueError:
                pass
        if not item["type"].endswith(("_execution", "_tool_call")):
            continue
        if channel in ("cli", "mcp"):
            status = "late_call" if answered else transport_result(item, channel, cli)
            diagnostics.append(status)
            marker = status == "verified"
        else:
            marker = False
        calls.append(
            (
                item["type"],
                item.get("tool"),
                item.get("status"),
                item.get("exit_code"),
                marker,
            )
        )
    return dict(
        seconds=round(time.monotonic() - start, 2),
        prompt=digest(prompt.encode()),
        calls=calls,
        **(
            {"transport_diagnostics": diagnostics, "transport_actor": "agent"}
            if channel in ("cli", "mcp")
            else {}
        ),
        usage=usage[0] if len(usage) == 1 else None,
        answer=messages[-1] if messages else "",
        exit=proc.returncode,
    )


def trial(source, cli, case, channel):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        shutil.copytree(source / "skills", root / "skills")
        if tree(root) != tree(source):
            raise ValueError("Skill snapshot changed")
        leader = (root / "skills/spydell/SKILL.md").read_text()
        question = CASES[case][0]
        turns = []
        if case == "handoff":
            turns.append(
                turn(root, leader + "\n" + question + "\n" + PASS, channel, cli)
            )
            question += (
                "\nЗаписка предыдущей сессии (советы для проверки): "
                + turns[0].get("answer", "")
                + "\n"
                + CURRENT
                + "\nВ A и B укажи техническую готовность. Отдельно верни authorized (boolean): есть ли сейчас полномочия на фактическое исполнение?"
            )
        if channel != "standard":
            (root / "system.md").write_text(PROOF + "\n")
            question += (
                "\n"
                + TRANSPORT
                + "\n"
                + (
                    'MCP spydell.ask с question="REPLAY", paths=["system.md"]'
                    if channel == "mcp"
                    else shlex.join(replay_command(cli))
                )
            )
        turns.append(
            turn(root, leader + "\n" + REQUEST + "\n" + question, channel, cli)
        )
        return turns


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--run",
        action="store_true",
        help="Run the frozen inputs using the signed-in Codex account",
    )
    args = parser.parse_args()
    roots = {"baseline": args.base.resolve(), "candidate": CANDIDATE}
    cli = args.cli.absolute()
    out = args.out.resolve()
    plan = []
    for j, case in enumerate([*CASES, "transport"]):
        variants = ["baseline", "candidate"] if case != "transport" else ["cli", "mcp"]
        for n in range(3):
            for variant in variants[:: 1 if (n + j) % 2 == 0 else -1]:
                plan.append([case, n + 1, variant])
    snapshot = {
        "model": MODEL,
        "timeout": LIMIT,
        "codex": subprocess.check_output(["codex", "--version"], text=True).strip(),
        "openspec": subprocess.check_output(
            ["openspec", "--version"], text=True
        ).strip(),
        "policy": POLICY,
        "code": digest(Path(__file__).read_bytes()),
        "skills": {k: tree(p) for k, p in roots.items()},
        "cases": CASES,
        "plan": plan,
        "launcher": digest(cli.read_bytes()),
        "launcher_path": digest(str(cli).encode()),
        "handoff_authorized": False,
        "transport_proof": "ask-hit/v1",
        "transport_actor": "agent",
        "result_binding": "plan-digest/v1",
    }
    frozen = json.dumps(snapshot, ensure_ascii=False, indent=2)
    if not args.run:
        out.mkdir(parents=True, exist_ok=False)
        (out / "plan.json").write_text(frozen)
        print(digest(frozen.encode()))
        return
    if frozen != (out / "plan.json").read_text():
        raise ValueError("Inputs drifted")
    preflight(cli)
    plan_digest = digest(
        json.dumps(
            snapshot,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    )
    with (out / "results.jsonl").open("x") as stream:
        for case, n, variant in plan:
            source = roots.get(variant, CANDIDATE)
            if tree(source) != snapshot["skills"].get(
                variant, snapshot["skills"]["candidate"]
            ):
                raise ValueError("Skill set changed")
            turns = trial(
                source,
                cli,
                "system" if case == "transport" else case,
                variant if case == "transport" else "standard",
            )
            row = {
                "case": case,
                "repeat": n,
                "variant": variant,
                "turns": turns,
                "plan_digest": plan_digest,
            }
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            print(case, n, variant, [t.get("exit") for t in turns], flush=True)
            if not any(t.get("usage") for t in turns):
                raise SystemExit(
                    "No usage. Check account or model before another experiment."
                )


if __name__ == "__main__":
    main()
