"""One E2E and one genuinely separate observation through two live transports."""

import asyncio
import importlib.util
import json
import sys
import unittest

from tests.test_testing import digest
from tests.test_testing_history import HistoryProject


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP SDK required")
class LiveAcceptance(HistoryProject):
    def test_direct_missing(self):
        asyncio.run(self.exercise())

    async def exercise(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        from tests.mcp_environment import mcp_environment

        project = self.plan["checks"]["Q01"]
        project.update(executor="agent", method="direct_ui")
        project.pop("binding")
        self.catalog["bindings"].pop("retry.card")
        self.save()
        rev = self.query()["revision"]
        self.run_doc["revision"] = rev
        direct = self.run_doc["attempts"].pop()
        self.run_doc["attempts"][0].update(
            adapter="web-tests", test="records.retry.e2e"
        )
        self.trust()
        file = self.home / "policy.json"
        policy = json.loads(file.read_text())
        policy["projects"][str(self.root)]["actors"] = {
            "qa-agent": {"executor": "agent", "channels": ["mcp"]}
        }
        file.write_text(json.dumps(policy))
        self.assertTrue(self.deliver()["trusted"])
        args = dict(change=self.change, build=self.build)
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "spydell", "--root", str(self.root), "mcp"],
            env=mcp_environment(self, self.root, "test.record", testing_home=self.home),
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()

            async def call(operation, **payload):
                response = await client.call_tool(
                    "execute", {"operation": operation, "arguments": payload}
                )
                self.assertFalse(response.isError, response)
                return json.loads(response.content[0].text)

            async def check(**extra):
                summary = await call("test.status", **args, **extra)
                flags = ("--selection", extra["selection"]) if extra else ()
                cli = self.cli("status", "--build", self.build, *flags)
                self.assertEqual(cli.returncode, 0, cli.stderr)
                self.assertEqual(summary, json.loads(cli.stdout))
                return summary

            initial = await check()
            self.assertEqual(initial["counts"]["passed"], 1)
            self.assertEqual(initial["next_check"], "Q01")
            card = await call(
                "test.render",
                change=self.change,
                case="Q01",
                recipient="agent",
            )
            self.assertEqual(len(card["cards"]), 1)
            self.assertEqual(card["cards"][0]["case_revision"], digest(self.card))
            steps = direct.pop("steps")
            direct.update(
                actor="qa-agent",
                executor="agent",
                channel="browser",
                status="blocked",
                reason="lab busy",
            )
            self.run_doc.update(run_id="blocked", attempts=[direct])

            async def submit():
                (self.root / "qa.json").write_text(json.dumps(self.run_doc))
                result = await call(
                    "test.record",
                    path="qa.json",
                    revision=rev,
                    **args,
                )
                self.assertTrue(result["trusted"])

            await submit()
            blocked = await check()
            self.assertEqual(blocked["counts"]["blocked"], 1)
            self.assertFalse(blocked["complete"])
            steps.append(
                dict(
                    id="reopen",
                    status="passed",
                    observed="Одна запись",
                    proof="artifact:read",
                )
            )
            direct.update(
                steps=steps, status="passed", execution_id="flow-42", attempt_id="copy"
            )
            self.run_doc.update(run_id="copied")
            await submit()
            self.assertFalse((await check())["complete"])
            direct.update(execution_id="independent", attempt_id="verified")
            self.run_doc.update(run_id="own")
            await submit()
            selected = dict(
                check_id="Q01",
                environment="lab-chromium",
                stage="integrated",
                run_id="own",
                attempt_id="verified",
                reason="Стенд доступен, все шаги повторены",
            )
            final = await check(selection=json.dumps([selected]))
            self.assertTrue(final["complete"], final)
            self.assertIsNone(final["next_check"])
