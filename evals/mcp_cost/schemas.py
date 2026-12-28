"""Capture complete SDK definitions and measure the serialized array once."""

import json
from importlib.metadata import version

COMPACT = {"ask", "execute", "show_interview", "test_run"}
ORIGINAL = COMPACT | {
    "config_check",
    "ids_export",
    "ids_compare",
    "move_preview",
    "move_apply",
    "init",
    "bundle_create",
    "transaction_recover",
    "test_query",
    "test_record",
}


def serialize(rows):
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


async def collect(client):
    rows, seen, cursor = [], set(), None
    while True:
        page = await client.list_tools(cursor=cursor)
        rows.extend(tool.model_dump(mode="json", by_alias=True, exclude_none=True) for tool in page.tools)
        cursor = page.nextCursor
        if cursor is None:
            return rows
        if cursor in seen:
            raise ValueError("Repeated tools/list cursor")
        seen.add(cursor)


async def capture(build, directory, python):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(command=python, cwd=directory, args=["-m", "spydell", "mcp"])
    async with stdio_client(server) as (read, write), ClientSession(read, write) as client:
        start = await client.initialize()
        return {
            "build": build,
            "sdk": version("mcp"),
            "pydantic": version("pydantic"),
            "initialize": start.model_dump(mode="json", by_alias=True, exclude_none=True),
            "tools": await collect(client),
        }


def compare(base, candidate, startup_proof, count):
    def measure(snapshot, expected):
        tools = snapshot["tools"]
        if sorted(t["name"] for t in tools) != sorted(expected):
            raise ValueError("Unexpected tools/list inventory")
        text = serialize(tools)
        return {"build": snapshot["build"], "bytes": len(text.encode()), "tokens": count(text)}

    if (base["sdk"], base["pydantic"]) != (candidate["sdk"], candidate["pydantic"]):
        raise ValueError("SDK or Pydantic mismatch")
    if not base["build"].startswith("dbc3cfc") or not candidate["build"].strip():
        raise ValueError("Invalid build")
    before = measure(base, ORIGINAL)
    if (before["bytes"], before["tokens"]) != (19950, 4850):
        raise ValueError(f"Unexpected reference: {before}")
    after = measure(candidate, COMPACT)
    return {
        "baseline": before,
        "candidate": after,
        "sdk": base["sdk"],
        "pydantic": base["pydantic"],
        "startup_proof": startup_proof,
        "within_limit": bool(startup_proof.strip()) and 5 * after["tokens"] <= 2 * before["tokens"],
    }
