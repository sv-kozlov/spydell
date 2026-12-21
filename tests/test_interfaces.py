"""Both transports operate on the same fixtures, with no background services."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from spydell.core import Reader
from spydell.state import Project

HAS_MCP = importlib.util.find_spec("mcp") is not None


class Interfaces(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.docs = self.root / "docs/.spydell/topic"
        self.docs.mkdir(parents=True)
        self.map = self.docs / "map.md"
        self.map.write_text(
            "# Карта\n\n| R9_Q11 | Владелец, №11 | Нельзя записывать изменения. |\n"
        )
        self.reader = Reader(Project(self.root))

    def test_strict_inputs(self):
        for name, args in [
            ("run", {}),
            ("ask", {"question": "ok", "root": "/"}),
            ("execute", {"operation": "archive", "change": "demo"}),
            ("execute", {"operation": "readiness", "change": "../demo"}),
            ("ask", {"question": "a", "limit": -1}),
            ("ask", {"question": "X", "history": "false"}),
            ("ask", {"question": "hello", "paths": ["../.git/config"]}),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.reader.call(name, args)

    def test_comparison(self):
        spec = self.root / "openspec/specs/records/spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("# Срок хранения\n\nСрок хранения: 30 дней")
        goal = self.root / "openspec/changes/extend/proposal.md"
        goal.parent.mkdir(parents=True)
        goal.write_text("Согласовано. Срок хранения: 90 дней")
        (self.docs / "report.md").write_text("Проверено. Срок хранения: 7 дней")
        r = self.reader.call("ask", {"question": "Срок хранения"})
        self.assertTrue(r["comparison"]["goal"])
        self.assertEqual(r["comparison"]["deviations"][0]["actual"], "7 дней")

    def test_api_rule(self):
        for name, value in [("api.yaml", "string"), ("copy.openapi.yaml", "integer")]:
            (self.root / name).write_text(
                "openapi: 3.1.0\ninfo: {version: v1}\ncomponents:\n  schemas:\n    Item:\n      properties:\n        code: {type: "
                + value
                + "}\n"
            )
        args = {"question": "Item.code"}
        self.assertTrue(self.reader.call("ask", args)["issues"])
        (self.root / "AGENTS.md").write_text("Источник API v1: api.yaml")
        after = self.reader.call("ask", args)
        self.assertEqual(after["comparison"]["differences"][0]["expected"], "string")
        self.assertFalse(after["issues"])
        (self.root / "AGENTS.md").write_text(
            "Источник API v1: api.yaml\nИсточник API v1: copy.openapi.yaml"
        )
        self.assertTrue(self.reader.call("ask", args)["issues"])

    def cli(self, *args):
        d = subprocess.run(
            [sys.executable, "-m", "spydell", "--root", str(self.root), *args],
            check=False,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(d.returncode, 0, d.stderr)
        return json.loads(d.stdout)

    @unittest.skipUnless(HAS_MCP, "MCP SDK")
    def test_stdio(self):
        import asyncio

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def run():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "spydell", "--root", str(self.root), "mcp"],
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
                await client.initialize()
                self.assertEqual(
                    {t.name for t in (await client.list_tools()).tools},
                    {"ask", "execute"},
                )

                async def ask(**options):
                    answer = await client.call_tool(
                        "ask", {"question": "№11", **options}
                    )
                    self.assertFalse(answer.isError, answer)
                    return json.loads(answer.content[0].text)

                self.assertEqual(await ask(), self.cli("ask", "№11"))
                self.assertTrue(
                    (
                        await client.call_tool(
                            "execute", {"operation": "write", "change": "demo"}
                        )
                    ).isError
                )
                self.assertTrue(
                    (
                        await client.call_tool("ask", {"question": "№11", "root": "/"})
                    ).isError
                )
                self.map.write_text(
                    self.map.read_text().replace("Нельзя", "Можно" * 80)
                )
                page = await ask(limit=80)
                self.map.write_text(self.map.read_text().replace("Можно", "Запрет"))
                updated = await ask(limit=80, cursor=page["cursor"])
                self.assertTrue(updated["restart"])
                self.assertFalse(updated["complete"])

        asyncio.run(run())
