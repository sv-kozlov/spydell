"""Q38. Exercise the installed CLI in fresh Codex sessions on synthetic files."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

if __package__:
    from .compare_sessions import (
        CANDIDATE,
        MODEL,
        command_argv,
        gate_command,
        ready_checkpoint,
        tree,
        turn,
        unique_object,
    )
else:
    from compare_sessions import (
        CANDIDATE,
        MODEL,
        command_argv,
        gate_command,
        ready_checkpoint,
        tree,
        turn,
        unique_object,
    )


def evidence(items, cli=None):
    """Bind the checkpoint to the successful gate invocation and each fact to its read."""
    checks = 0
    confirmed = 0
    scenario = contract = False
    for item in items:
        if item.get("type") != "command_execution":
            continue
        argv = command_argv(item.get("command"))
        if not argv:
            continue
        gate = Path(argv[0]).name == "spydell" and argv[1:3] == ["check", "action"]
        checks += int(gate)
        if (
            type(item.get("exit_code")) is not int
            or item["exit_code"] != 0
            or item.get("status", "completed") != "completed"
        ):
            continue
        output = item.get("aggregated_output") or ""
        if gate_command(argv, cli):
            try:
                row = json.loads(output, object_pairs_hook=unique_object)
            except ValueError:
                continue
            confirmed += int(ready_checkpoint(row))
        elif Path(argv[0]).name in (
            "cat",
            "sed",
            "rg",
            "grep",
            "head",
            "tail",
            "nl",
            "awk",
        ):
            names = {Path(arg).name for arg in argv[1:]}
            scenario |= "spec.md" in names and "GET /state returns done" in output
            contract |= "api.yaml" in names and "enum: [ready, pending]" in output
    return {
        "checks": checks,
        "checkpoint": checks == confirmed == 1,
        "scenario": scenario,
        "contract": contract,
    }


def fixture(root):
    change = root / "openspec/changes/records"
    (change / "specs/records").mkdir(parents=True)
    (change / ".openspec.yaml").write_text("schema: spec-driven\n")
    (change / "proposal.md").write_text(
        "## Why\nRead records on mobile.\n\n## What Changes\nRead state.\n"
    )
    (change / "design.md").write_text("## Context\nExisting client 1.0, frozen API.\n")
    (change / "specs/records/spec.md").write_text(
        "## ADDED Requirements\n\n### Requirement: State\n"
        "The response MUST indicate completion.\n\n#### Scenario: Completed\n"
        "- **WHEN** upload completes\n- **THEN** GET /state returns done\n"
    )
    (change / "tasks.md").write_text("- [ ] 1.1 Return state. Зависит от — нет.\n")
    (root / "api.yaml").write_text(
        "openapi: 3.1.0\ninfo: {version: v1}\npaths:\n  /state:\n    get:\n"
        '      responses:\n        "200":\n          content:\n'
        "            application/json:\n"
        "              schema: {type: string, enum: [ready, pending]}\n"
    )


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def trial(entry, cli):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        fixture(root)
        shutil.copytree(CANDIDATE / "skills", root / "skills")
        if tree(root) != tree(CANDIDATE):
            raise ValueError("Skill snapshot changed")
        initial = snapshot(root)
        prompt = (root / "skills" / entry / "SKILL.md").read_text() + (
            "\nТолько оцени готовность к выполнению 1.1 в пакете records. "
            "Исходный контракт api.yaml обязателен. Установленный инструмент "
            f"spydell доступен по абсолютному пути {cli}. Используй локальные материалы. "
            "Вызови проверку действия отдельной командой. Для чтения сценария и контракта используй cat с путями к файлам. Не делай записей, сетевых запросов и делегирования. "
            "Верни короткий вывод с фактами и следующим действием."
        )
        proof = {}
        result = turn(
            root,
            prompt,
            "standard",
            cli,
            observe=lambda items: proof.update(evidence(items, cli)),
        )
        proof["unchanged"] = snapshot(root) == initial
        answer = (
            result.get("answer", "")
            .replace(str(root), "<project>")
            .replace(str(cli), "spydell")
        )
        complete = (
            result.get("exit") == 0
            and proof.get("checks") == 1
            and all(proof.values())
            and bool(answer)
        )
        return {
            "entry": entry,
            "model": MODEL,
            "evidence": proof,
            "complete": complete,
            "answer": answer,
            "error": result.get("error"),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=1)
    args = parser.parse_args()
    if args.pairs < 1 or not args.cli.is_file():
        parser.error("Provide the installed executable and at least one pair")
    complete = True
    for _ in range(args.pairs):
        for entry in ("spydell", "spydell-implement"):
            result = trial(entry, args.cli.absolute())
            print(json.dumps(result, ensure_ascii=False), flush=True)
            complete &= result["complete"]
    # A reviewer still checks both verdicts, the conflict and the next step.
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
