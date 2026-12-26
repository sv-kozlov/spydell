"""Public contract for a direct call with no catalog round trip."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from spydell.readiness import revision

if __package__:
    from .test_execution import Sandbox, write
else:
    from test_execution import Sandbox, write


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class Readiness(Sandbox):
    def test_blocker_change_updates_one_next_step_without_command_help(self):
        from spydell.core import Reader
        from spydell.mcp_adapter import dispatch

        reader = Reader(self.project)
        query = dict(operation="readiness", arguments=dict(change="records", task="1.3"))
        for first, second, waiting in ((" ", " ", ["1.1", "1.2"]), ("x", " ", ["1.2"]), ("x", "x", [])):
            write(self.tasks, f"- [{first}] 1.1 First. Depends on none.\n"
                  + f"- [{second}] 1.2 Second. Depends on none.\n"
                  + "- [ ] 1.3 Last. Depends on 1.1, 1.2.\n")
            stamp = revision(self.change)
            write(self.change / "acceptance/spec-review.md",
                  f"Independent review: pass\nReviewed revision: {stamp}\n"
                  + "".join(f"Verified {n}: {stamp} fixture-proof\n" for n in ("1.1", "1.2") if n not in waiting))
            result = dispatch(reader, "execute", query)
            self.assertEqual(result["blocked"].get("1.3", []), waiting)
            self.assertNotIn("hints", result)
            if waiting:
                self.assertIn(waiting[0], result["next"])
                self.assertNotIn("1.2" if waiting[0] == "1.1" else "1.1", result["next"])
            else:
                self.assertEqual(result["candidates"], ["1.3"])
                self.assertNotIn("1.2", result["next"])

    def test_direct_readiness(self):
        write(
            self.tasks,
            "- [ ] 1.1 Retry. Depends on none.\n- [ ] 1.2 Metrics. Depends on 1.1.\n",
        )
        stamp = revision(self.change)
        review = self.change / "acceptance/spec-review.md"
        write(review, f"Independent review: pass\nReviewed revision: {stamp}\n")
        cmd = [sys.executable, "-m", "spydell", "--root", str(self.root)]
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "spydell", "--root", str(self.root), "mcp"],
            env=dict(os.environ),
        )

        async def run():
            async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
                await client.initialize()
                fields = dict(change="records", task="1.2")
                for ready in (False, True):
                    answer = await client.call_tool(
                        "execute", dict(operation="readiness", arguments=fields)
                    )
                    self.assertFalse(answer.isError, answer.content)
                    body = json.loads(answer.content[0].text)
                    cli = subprocess.check_output(
                        cmd
                        + ["check", "readiness", "--change", "records", "--task", "1.2"]
                    )
                    self.assertEqual(body, json.loads(cli))
                    if ready:
                        self.assertEqual(body["candidates"], ["1.2"])
                    else:
                        self.assertEqual(body["blocked"]["1.2"], ["1.1"])
                        write(
                            self.tasks,
                            self.tasks.read_text().replace("[ ] 1.1", "[x] 1.1"),
                        )
                        write(
                            review,
                            review.read_text()
                            + f"Verified 1.1: {stamp} fixture-proof\n",
                        )
                invalid = await client.call_tool(
                    "execute",
                    dict(operation="readiness", arguments={**fields, "extra": True}),
                )
                self.assertTrue(invalid.isError)

        asyncio.run(run())
