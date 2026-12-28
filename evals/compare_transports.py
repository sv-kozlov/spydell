"""Measure both installed transports on identical synthetic files, no model calls."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import tiktoken


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


async def trial(cli, root, project):
    tok = tiktoken.get_encoding("o200k_base")

    def count(value):
        return len(tok.encode_ordinary(value))

    doc = root / "openspec/changes/demo/tasks.md"
    doc.parent.mkdir(parents=True)
    doc.write_text(f"- [ ] 9.7 {project} waiting\n")
    for name, value in (("api.yaml", "string"), ("copy.openapi.yaml", "integer")):
        (root / name).write_text(
            "openapi: 3.1.0\ninfo: {version: v1}\ncomponents:\n  schemas:\n    Item:\n      properties:\n        code: {type: "
            + value
            + "}\n"
        )
    env = dict(
        PATH=os.environ["PATH"],
        HOME=str(root),
        PYTHONDONTWRITEBYTECODE="1",
        OPENSPEC_TELEMETRY="0",
    )
    params = StdioServerParameters(command=str(cli), args=["mcp"], cwd=root, env=env)

    def command(*args):
        return subprocess.check_output(
            [cli, *args], text=True, cwd=root, env=env, timeout=25
        ).strip()

    cli_help = count(command("ask", "--help"))
    start = perf_counter()
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()
        tools = (await client.list_tools()).tools
        assert {t.name for t in tools} == {"ask", "execute", "test_run", "show_interview"}
        catalog = count(
            encode([t.model_dump(exclude_none=True, mode="json") for t in tools])
        )
        results = {
            "project": project,
            "catalog": catalog,
            "help": cli_help,
            "start_ms": round((perf_counter() - start) * 1000),
            "requests": [],
        }
        previous = None
        for action in ("first", "repeat", "edit", "lost", "ambiguous"):
            if action == "edit":
                doc.write_text(doc.read_text().replace("waiting", "changed"))
            if action == "lost":
                previous = "0" * 64
            query = "Item.code" if action == "ambiguous" else "9.7"
            options = {"question": query, "session": "S", "recipient": "R"}
            args = ["ask", query, "--session", "S", "--recipient", "R"]
            if action != "ambiguous":
                options["paths"] = ["openspec/changes/demo/tasks.md"]
                args += ["--path", "openspec/changes/demo/tasks.md"]
            if previous and action != "ambiguous":
                options["previous"] = previous
                args += ["--previous", previous]
            start = perf_counter()
            raw = await asyncio.to_thread(command, *args)
            native = json.loads(raw)
            split = perf_counter()
            reply = await client.call_tool("ask", options)
            end = perf_counter()
            assert not reply.isError
            body = reply.content[0].text
            remote = json.loads(body)
            assert native["mode"] == "full"
            assert remote["version"] == native["version"]
            if action in ("first", "lost", "ambiguous"):
                assert native == remote
            else:
                assert remote["mode"] == "delta"
                assert all(hit in native["hits"] for hit in remote["hits"]), (
                    action,
                    remote,
                )
                assert all(
                    hit in remote["hits"]
                    for hit in native["hits"]
                    if hit.get("required")
                )
                assert native["issues"] == remote["issues"]
            if action == "ambiguous":
                assert remote["issues"]
            elif action != "repeat":
                assert any(
                    f"9.7 {project} " in hit["text"] for hit in remote["hits"]
                ), (action, remote)
            if action == "edit":
                assert "changed" in body and "waiting" not in body
            previous = native["version"]
            results["requests"].append(
                dict(
                    action=action,
                    mode=remote["mode"],
                    cli=[
                        count("spydell " + " ".join(args)),
                        count(raw),
                        round((split - start) * 1000, 1),
                    ],
                    mcp=[
                        count(encode({"name": "ask", "arguments": options})),
                        count(body),
                        round((end - split) * 1000, 1),
                    ],
                )
            )
        return results


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    for project in ("A", "B"):
        with tempfile.TemporaryDirectory() as work:
            print(
                encode(await trial(args.cli.absolute(), Path(work).resolve(), project))
            )


if __name__ == "__main__":
    asyncio.run(main())
