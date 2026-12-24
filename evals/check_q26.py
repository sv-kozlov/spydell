"""Replay Q26 via CLI and MCP stdio on disposable copies of CARDIO, without a model."""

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


async def check(source, root, command):
    copy_tree(source / "openspec", root / "openspec")
    spec = root / "openspec/specs/kairost-site/measurements/spec.md"
    if len(re.findall(r"\bR1_Q2\b", spec.read_text(encoding="utf-8"))) < 2:
        raise ValueError("Вход Q26 изменился, нужны два упоминания R1_Q2 в спецификации")
    topic = root / "docs/.spydell/topic/map.md"
    topic.parent.mkdir(parents=True)
    topic.write_text("Решение R1_Q2 — дождаться версии договора.\n", encoding="utf-8")
    server = StdioServerParameters(
        command=command, args=["mcp"], cwd=str(root),
        env={"PATH": os.environ["PATH"], "OPENSPEC_TELEMETRY": "0", "DO_NOT_TRACK": "1"},
    )
    results = []
    async with stdio_client(server) as (r, w), ClientSession(r, w) as client:
        build = (await client.initialize()).serverInfo.version

        async def compare(stage, name):
            path = f"docs/.spydell/{name}/map.md"
            args = {"question": "R1_Q2", "paths": [path]}
            before = snapshot(root)
            answer = await client.call_tool("ask", args)
            if answer.isError:
                raise ValueError(f"{stage} {name}: ошибка MCP")
            mcp = json.loads(answer.content[0].text)
            cli = json.loads(await asyncio.to_thread(
                subprocess.check_output, [command, "ask", "R1_Q2", "--path", path],
                cwd=root, timeout=60,
            ))
            if before != snapshot(root):
                raise AssertionError(f"{stage} {name}: изменены файлы копии")
            if mcp != cli or not cli["complete"] or cli["authorized"] or cli["issues"]:
                raise AssertionError(f"{stage} {name}: расхождение или неполный ответ")
            hits = cli["hits"]
            if ([h["path"] for h in hits] != [path] or hits[0]["kind"] != "decision"
                    or "R1_Q2" not in hits[0]["text"]):
                raise AssertionError(f"{stage} {name}: источники {[h['path'] for h in hits]}")
            results.append(dict(stage=stage, path=path, line=hits[0]["line"], version=cli["version"]))

        await compare("partial", "topic")
        # Keep the MCP session alive across both changes of the available maps.
        maps = source / "docs/.spydell"
        if (maps / "topic").exists():
            raise ValueError("Имя topic уже используется в CARDIO")
        copy_tree(maps, root / "docs/.spydell")
        for name in ("topic", "hronos3-client", "kairost-site"):
            await compare("full", name)
        for name in ("hronos3-client", "kairost-site"):
            folder = root / "docs/.spydell" / name
            folder.rename(root.parent / name)
        await compare("reduced", "topic")
    return dict(build=build, checks=results, model_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Корень CARDIO")
    parser.add_argument("--spydell", default="spydell", help="Проверяемая команда")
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
