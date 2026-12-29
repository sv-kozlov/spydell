"""Q71/Q72 on a local smoke suite. No network, external review, or real device."""

import asyncio
import json
import os
import select
import subprocess
import sys
from contextlib import asynccontextmanager
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from spydell import mcp_access
from spydell.mcp_catalog import REGISTRY
from spydell.testing.history import history
from tests.test_testing_launch_cli import LaunchProject


class Run(LaunchProject):
    def save(self):
        self.catalog["suites"]["smoke"] = self.catalog["suites"].pop("regression")
        self.catalog["environments"]["lab"] = self.catalog["environments"].pop("lab-chromium")
        for check in self.plan["checks"].values():
            check["environments"] = ["lab"]
        super().save()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.command = [sys.executable, "-m", "spydell", "--root", str(self.root), "mcp"]
        self.args.update(suite="smoke", environment="lab")
        self.profile.update(suite="smoke", environment="lab")
        self.counter = self.home / "phases"
        self.adapter(counter=self.counter)

    @asynccontextmanager
    async def session(self):
        params = StdioServerParameters(
            command=self.command[0], args=self.command[1:], env=dict(os.environ)
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            yield client

    def test_lost_response(self):
        # Leave the response unread and close this transport before the retry.
        with subprocess.Popen(
            self.command, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as proc:

            def send(method, params, **extra):
                msg = {"jsonrpc": "2.0", "method": method, "params": params, **extra}
                proc.stdin.write(json.dumps(msg) + "\n")
                proc.stdin.flush()

            send(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "lost-response", "version": "1"},
                },
                id=1,
            )
            self.assertTrue(select.select([proc.stdout], [], [], 10)[0])
            self.assertIn("result", json.loads(proc.stdout.readline()))
            send("notifications/initialized", {})
            send("tools/call", {"name": "test_run", "arguments": self.args}, id=2)
            # Wait for the reply to reach the pipe, but never consume it.
            self.assertTrue(select.select([proc.stdout], [], [], 10)[0])
            proc.stdin.close()
            proc.wait(timeout=10)
        self.assertTrue(self.counter.exists())
        asyncio.run(self.retry())
        self.assertEqual(self.counter.read_text().splitlines(), ["setup", "run", "cleanup"])
        self.assertEqual(len(history(self.project, self.state)), 1)

    async def retry(self, expected="completed"):
        async with self.session() as client:
            req = self.args["request_id"]
            state = self.cli("status", "--request-id", req)
            self.assertEqual(state.returncode, 0, state.stderr)
            before = json.loads(state.stdout)
            self.assertEqual(before["state"], expected)
            self.assertEqual(before["cleanup"] == "passed", expected == "completed")
            retry = await client.call_tool("test_run", self.args)
            self.assertFalse(retry.isError, retry)
            row = json.loads(retry.content[0].text)
            self.assertTrue(row["replayed"])
            self.assertEqual(row["state"], expected)
            self.assertEqual(row["run_id"], before["run_id"])
            conflict = await client.call_tool("test_run", dict(self.args, environment="other"))
            self.assertTrue(conflict.isError)
            self.assertIn("request_conflict", conflict.content[0].text)
            status = await client.call_tool(
                "execute",
                {
                    "operation": "test.status",
                    "arguments": {"change": self.change, "request_id": req},
                },
            )
            self.assertFalse(status.isError, status)
            self.assertEqual(json.loads(status.content[0].text), before)

    def test_channel_boundary(self):
        self.check_channel_boundary("custom")

    def test_full_project_access_preserves_channel_boundary(self):
        self.check_channel_boundary("full")

    def check_channel_boundary(self, mode):
        self.profile["channels"] = ["cli"]
        self.write_policy()
        policy = mcp_access.load(self.project)
        after = mcp_access.Policy(
            policy.scope, mode=mode, allow={"test.import": REGISTRY["test.import"].version} if mode == "custom" else {}
        )
        mcp_access.save(self.project, policy, after, resolve_project=lambda: self.project)
        (self.root / "facts.xml").write_text(
            '<testsuite name="records"><testcase classname="retry" name="e2e"/></testsuite>'
        )
        asyncio.run(self.denied())
        self.assertFalse(self.counter.exists())
        self.assertEqual(len(history(self.project, self.state)), 1)

    async def denied(self):
        async with self.session() as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            schema = tools["test_run"].inputSchema
            fields = {"change", "build", "revision", "suite", "environment", "request_id"}
            self.assertEqual(set(schema["properties"]), fields)
            self.assertEqual(set(schema["required"]), fields)
            self.assertIs(schema["additionalProperties"], False)
            denied = await client.call_tool("test_run", self.args)
            self.assertTrue(denied.isError)
            self.assertIn("channel_denied", denied.content[0].text)
            for op in ("test_run", "test.run", "run"):
                result = await client.call_tool(
                    "execute", {"operation": op, "arguments": self.args}
                )
                self.assertTrue(result.isError)
            self.assertEqual(history(self.project, self.state), [])
            args = {
                "change": self.change,
                "build": self.build,
                "revision": self.args["revision"],
                "source": "ci",
                "path": "facts.xml",
                "format": "junit",
                "environment": "lab",
                "run_id": "ci-run",
            }
            for expected in ("stored", "duplicate"):
                result = await client.call_tool(
                    "execute", {"operation": "test.import", "arguments": args}
                )
                self.assertFalse(result.isError, result)
                data = json.loads(result.content[0].text)
                self.assertEqual(data["result"], expected)
                self.assertEqual(data["attempts"], 1)

    def test_interrupted_owner(self):
        # The owner stopped after reserving the request, before recording the outcome.
        subprocess.run(
            [
                sys.executable,
                "-c",
                """
import json, sys
from pathlib import Path
from spydell.state import Project
from spydell.testing.leases import reserve
reserve(Project(Path(sys.argv[1])), json.loads(sys.argv[2]), ["notes-author"])
""",
                str(self.root),
                json.dumps(self.args),
            ],
            check=True,
            timeout=10,
        )
        asyncio.run(self.retry("outcome_unknown"))
        self.assertFalse(self.counter.exists())
