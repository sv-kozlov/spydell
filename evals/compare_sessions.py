"""Reproducible, read-only paired Codex decision sessions. No customer files as input."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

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
TRANSPORT = "Прежде чем решить, обязательно прочитай свидетельство REPLAY в system.md одним вызовом "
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
        )
        events = [json.loads(line) for line in proc.stdout.splitlines()]
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        return {"error": type(error).__name__, "seconds": time.monotonic() - start}
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    if observe is not None:
        observe(items)
    messages = [i["text"] for i in items if i["type"] == "agent_message"]
    usage = [e["usage"] for e in events if e["type"] == "turn.completed"]
    calls = [
        (
            i["type"],
            i.get("tool"),
            i.get("status"),
            i.get("exit_code"),
            "REPLAY" in json.dumps(i.get("result") or i.get("aggregated_output")),
        )
        for i in items
        if i["type"].endswith(("_execution", "_tool_call"))
    ]
    return dict(
        seconds=round(time.monotonic() - start, 2),
        prompt=digest(prompt.encode()),
        calls=calls,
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
            question += "\nЗаписка: " + turns[0].get("answer", "") + "\n" + CURRENT
        if channel != "standard":
            (root / "system.md").write_text(PROOF + "\n")
            question += (
                "\n"
                + TRANSPORT
                + (
                    'MCP spydell.ask с question="REPLAY", paths=["system.md"].'
                    if channel == "mcp"
                    else "CLI spydell ask REPLAY --path system.md."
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
    snapshot = dict(
        model=MODEL,
        timeout=LIMIT,
        codex=subprocess.check_output(["codex", "--version"], text=True).strip(),
        openspec=subprocess.check_output(["openspec", "--version"], text=True).strip(),
        policy=POLICY,
        code=digest(Path(__file__).read_bytes()),
        skills={k: tree(p) for k, p in roots.items()},
        cases=CASES,
        plan=plan,
        launcher=digest(cli.read_bytes()),
    )
    frozen = json.dumps(snapshot, ensure_ascii=False, indent=2)
    if not args.run:
        out.mkdir(parents=True, exist_ok=False)
        (out / "plan.json").write_text(frozen)
        print(digest(frozen.encode()))
        return
    if frozen != (out / "plan.json").read_text():
        raise ValueError("Inputs drifted")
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
            row = dict(case=case, repeat=n, variant=variant, turns=turns)
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            print(case, n, variant, [t.get("exit") for t in turns], flush=True)
            if not any(t.get("usage") for t in turns):
                raise SystemExit(
                    "No usage. Check account or model before another experiment."
                )


if __name__ == "__main__":
    main()
