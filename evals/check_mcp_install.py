"""Exercise the installed wheel outside the checkout, without any model calls."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from check_codex_mcp import check_inventory, operation


async def check():
    with tempfile.TemporaryDirectory() as home:
        root = Path(home) / "project"
        root.mkdir()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-I", "-m", "spydell", "mcp"],
            cwd=str(root),
            env={"HOME": home, "OPENSPEC_TELEMETRY": "0"},
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            check_inventory([tool.name for tool in (await session.list_tools()).tools])
            found = await session.call_tool(
                "ask", {"source": "catalog", "operation": "config.check"}
            )
            call = operation("config.check")
            if found.isError or json.loads(found.content[0].text)["example"] != call:
                raise ValueError("Missing or incompatible config.check example")
            result = await session.call_tool("execute", call)
            if (
                result.isError
                or Path(json.loads(result.content[0].text)["root"]).resolve()
                != root.resolve()
            ):
                raise ValueError("Unexpected root from the installed MCP")


if __name__ == "__main__":
    asyncio.run(check())
