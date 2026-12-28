"""Replay Q26 and R20 via CLI and MCP stdio on disposable copies of CARDIO."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def snapshot(root):
    return {
        f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in root.rglob("*") if f.is_file()
    }


def copy_tree(source, destination):
    if source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError(f"В источнике есть символические ссылки: {source}")
    shutil.copytree(source, destination, dirs_exist_ok=True)


def blocked_change(root, command):
    """Isolate a decision blocker from unrelated acceptance checks in a disposable copy."""
    change = root / "openspec/changes/reader-demo"
    change.mkdir()
    files = {
        ".openspec.yaml": "schema: spydell\n",
        "proposal.md": "# Reader\n\n## Why\nReliable totals.\n\n## What Changes\nRead a total.\n",
        "design.md": "## Open Questions\n- [ ] 1.1 R1_Q2 — срок?\n",
        "tasks.md": "- [ ] 1.1 Model. Зависит от — нет.\n",
        "specs/billing/spec.md": (
            "## ADDED Requirements\n\n### Requirement: Billing\nThe invoice MUST show a total.\n\n"
            "#### Scenario: Amount\n- **WHEN** loaded\n- **THEN** total is shown\n"
        ),
        "acceptance/qa-plan.md": "User QA not applicable: isolated batch job.",
        "acceptance/spec-matrix.md": (
            "| Requirement | Scenario | Test |\n|---|---|---|\n| Billing | Amount | test_amount |\n"
        ),
    }
    for path, body in files.items():
        target = change / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    cmd = [command, "check", "readiness", "--change", change.name]
    revision = json.loads(subprocess.check_output(cmd, cwd=root, timeout=60))["revision"]
    (change / "acceptance/spec-review.md").write_text(
        f"# TEST ONLY\nНезависимое ревью: готово\nПроверенная редакция: {revision}\n", encoding="utf-8",
    )
    return cmd


async def check(source, root, command):
    copy_tree(source / "openspec", root / "openspec")
    spec = root / "openspec/specs/kairost-site/measurements/spec.md"
    if len(re.findall(r"\bR1_Q2\b", spec.read_text(encoding="utf-8"))) < 2:
        raise ValueError("Вход Q26 изменился, нужны два упоминания R1_Q2 в спецификации")
    topic = root / "docs/.spydell/topic/map.md"
    topic.parent.mkdir(parents=True)
    topic.write_text("Решение R1_Q2 — дождаться версии контракта.\n", encoding="utf-8")
    readiness = blocked_change(root, command)
    change = root / "openspec/changes/v2"
    if change.exists():
        raise ValueError("Имя пакета v2 уже используется в CARDIO")
    requirement = change / "specs/pay/spec.md"
    requirement.parent.mkdir(parents=True)
    requirement.write_text(
        "### Requirement: R10\n\nОснование R9_Q11. См. [повтор](../../design.md#повтор).",
        encoding="utf-8",
    )
    (change / "design.md").write_text("# Повтор\nПроверить клиент", encoding="utf-8")
    proposal = change / "proposal.md"
    proposal.write_text("# v2", encoding="utf-8")
    decision = "docs/.spydell/r20-example/map.md"
    server = StdioServerParameters(
        command=command, args=["mcp"], cwd=str(root),
        env={"PATH": os.environ["PATH"], "OPENSPEC_TELEMETRY": "0", "DO_NOT_TRACK": "1"},
    )
    results, r20 = [], []
    async with stdio_client(server) as (r, w), ClientSession(r, w) as client:
        build = (await client.initialize()).serverInfo.version

        async def pair(stage, method, args, cmd):
            before = snapshot(root)
            answer = await client.call_tool(method, args)
            if answer.isError:
                raise ValueError(f"{stage} {method}: ошибка MCP")
            mcp = json.loads(answer.content[0].text)
            cli = json.loads(await asyncio.to_thread(
                subprocess.check_output, cmd, cwd=root, timeout=60,
            ))
            if before != snapshot(root):
                raise AssertionError(f"{stage} {method}: изменены файлы копии")
            if mcp != cli or cli["authorized"]:
                raise AssertionError(f"{stage} {method}: расхождение или разрешён запуск")
            return cli

        async def compare(stage, name):
            path = f"docs/.spydell/{name}/map.md"
            cli = await pair(stage, "ask", {"question": "R1_Q2", "paths": [path]},
                             [command, "ask", "R1_Q2", "--path", path])
            if not cli["complete"] or cli["issues"]:
                raise AssertionError(f"{stage} {name}: неполный ответ")
            hits = cli["hits"]
            if ([h["path"] for h in hits] != [path] or hits[0]["kind"] != "decision"
                    or "R1_Q2" not in hits[0]["text"]):
                raise AssertionError(f"{stage} {name}: источники {[h['path'] for h in hits]}")
            results.append(dict(stage=stage, path=path, line=hits[0]["line"], version=cli["version"]))

        async def check_requirement(stage, alternative=None):
            cli = await pair(stage, "ask", {"question": "R10"}, [command, "ask", "R10"])
            expected = {(requirement.relative_to(root).as_posix(), 1),
                        ("openspec/changes/v2/design.md", 1), (decision, 2)}
            if alternative:
                expected.add((alternative, 1))
            sources = [(h["path"], h["line"]) for h in cli["hits"]]
            if sorted(sources) != sorted(expected) or cli["complete"] != (alternative is None):
                raise AssertionError(f"{stage} R20: {sources}, {cli['issues']}")
            if alternative and sum(
                h["kind"] == "decision" and h["basis"].startswith("Возможный адрес")
                for h in cli["hits"]
            ) != 2:
                raise AssertionError("Неоднозначный код привязан к карте")
            r20.append(dict(stage=stage, sources=sources, complete=cli["complete"], issues=cli["issues"]))

        gate = await pair("Q26", "execute", {"operation": "readiness", "arguments": {"change": "reader-demo"}}, readiness)
        if (gate["issues"] or gate["candidates"] or gate["ready"] != ["1.1"]
                or gate["blockers"] != {"1.1": ["design.md:2 — - [ ] 1.1 R1_Q2 — срок?"]}):
            raise AssertionError("Q26: задача должна ждать только решения R1_Q2 из design.md:2")
        await compare("partial", "topic")
        (root / decision).parent.mkdir()
        (root / decision).write_text("# Решения\n| R9_Q11 | Утверждено | Только чтение |", encoding="utf-8")
        await check_requirement("partial")
        # Keep the MCP session alive across both changes of the available maps.
        maps = source / "docs/.spydell"
        if any((maps / name).exists() for name in ("topic", "r20-example", "r20-other")):
            raise ValueError("Имя контрольной карты уже используется в CARDIO")
        copy_tree(maps, root / "docs/.spydell")
        for name in ("topic", "hronos3-client", "kairost-site"):
            await compare("full", name)
        await check_requirement("full")
        other = "docs/.spydell/r20-other/map.md"
        (root / other).parent.mkdir()
        (root / other).write_text("| R9_Q11 | Другая область |", encoding="utf-8")
        await check_requirement("ambiguous", other)
        proposal.write_text(f"# v2\n[Карта](../../../{decision})", encoding="utf-8")
        await check_requirement("scoped")
        proposal.write_text("# v2", encoding="utf-8")
        (root / other).rename(root.parent / "other.md")
        for name in ("hronos3-client", "kairost-site"):
            folder = root / "docs/.spydell" / name
            folder.rename(root.parent / name)
        await compare("reduced", "topic")
        await check_requirement("reduced")
    return dict(build=build, checks=results, blockers=gate["blockers"], r20=r20, model_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="CARDIO project root")
    parser.add_argument("--spydell", default="spydell", help="Command to check")
    args = parser.parse_args()
    command = shutil.which(args.spydell)
    if not command:
        parser.error("Не найдена команда Spydell")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "project"
        result = asyncio.run(check(args.root.resolve(strict=True), root, os.path.abspath(command)))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
