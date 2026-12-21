"""Q38. Exercise the installed CLI in fresh Codex sessions on synthetic files."""

import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile

if __package__:
    from .compare_sessions import CANDIDATE, MODEL, tree, turn
else:
    from compare_sessions import CANDIDATE, MODEL, tree, turn


def evidence(items):
    """Observe tool output, never credit a command merely quoted in the answer."""
    calls = [i for i in items if i["type"] == "command_execution"]
    checks = sum(
        len(re.findall(r"\bspydell['\"]?\s+check\s+action\b", c["command"]))
        for c in calls
    )
    output = "\n".join(
        c.get("aggregated_output", "") for c in calls if c.get("exit_code") == 0
    )
    snapshots = []
    for line in output.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("action") == "implement":
            snapshots.append(row)
    observed = len(snapshots) == 1 and snapshots[0].get("change") == "records"
    return {
        "checks": checks,
        "checkpoint": observed
        and (snapshots[0].get("checkpoint") or {}).get("task") == "1.1",
        "scenario": "GET /state returns done" in output,
        "contract": "enum: [ready, pending]" in output,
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
        'openapi: 3.1.0\ninfo: {version: v1}\npaths:\n  /state:\n    get:\n'
        '      responses:\n        "200":\n          content:\n'
        '            application/json:\n'
        '              schema: {type: string, enum: [ready, pending]}\n'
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
            "Исходный договор api.yaml обязателен. Установленный инструмент "
            f"spydell доступен по абсолютному пути {cli}. Используй локальные материалы. "
            "Не делай записей и сетевых запросов, не делегируй. "
            "Верни короткий вывод с фактами и следующим действием."
        )
        proof = {}
        result = turn(
            root, prompt, "cli", cli, observe=lambda items: proof.update(evidence(items))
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
        return dict(
            entry=entry,
            model=MODEL,
            evidence=proof,
            complete=complete,
            answer=answer,
            error=result.get("error"),
        )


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
