"""Explicit launch through the actual CLI."""

import json
from tests.test_testing_permission import PermissionProject


class LaunchProject(PermissionProject):
    def adapter(self, fail_phase=None, status="passed", *, counter=None):
        self.script.write_text(f"""import json
with open("assignment.json") as f: data=json.load(f)
if {counter is not None}:
    with open({str(counter)!r}, "a") as out:
        print(data["phase"], file=out)
if data["phase"]=={fail_phase!r}:
    raise SystemExit(7)
if data["phase"]=="run":
    for row in data["checks"]:
        key=row["check_id"]
        facts=dict(check_id=key,status={status!r},observed="response",proof="assert:"+key)
        if key=="Q01":
            facts["channel"]="browser"
            for step in row["steps"]:
                print(json.dumps(dict(facts,step_id=step)))
        print(json.dumps(dict(facts,execution_id="execution-"+key)))
""")
        self.allow()


class LaunchCLI(LaunchProject):
    def invoke(self, **changes):
        args = dict(self.args, **changes)
        args.pop("change")
        return self.cli(
            "run",
            *(v for k, s in args.items() for v in ("--" + k.replace("_", "-"), s)),
        )

    def test_denied(self):
        self.profile["channels"] = ["mcp"]
        self.write_policy()
        self.assertIn("channel_denied", self.invoke().stderr)
        self.assertNotEqual(self.invoke(argv="bad").returncode, 0)

    def test_execute_cli(self):
        self.adapter()
        response = self.invoke()
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(json.loads(response.stdout)["attempts"], 2)
        self.assertTrue(self.query("status", build=self.build)["complete"])

    def test_run_failure_keeps_json(self):
        for phase, state, status in (
            ("setup", "failed", "setup_failed"),
            ("run", "failed", "tool_error"),
            ("cleanup", "cleanup_failed", "completed"),
        ):
            with self.subTest(phase=phase):
                self.adapter(fail_phase=phase)
                response = self.invoke(request_id=phase)
                result = json.loads(response.stdout)
                self.assertEqual(result["state"], state)
                self.assertEqual(result["command"]["status"], status)
                self.assertEqual(response.returncode, 1)

    def test_failed_checks_and_replay(self):
        self.adapter(status="failed")
        for replayed in (False, True):
            response = self.invoke()
            result = json.loads(response.stdout)
            self.assertEqual(result["replayed"], replayed)
            self.assertEqual(result["command"]["status"], "test_failed")
            self.assertEqual(result["command"]["exit"], 0)
            self.assertEqual(response.returncode, 1)

    def test_import_conflict_keeps_json(self):
        self.deliver()
        for status, expected, code in (
            ("passed", "duplicate", 0),
            ("failed", "conflict", 1),
        ):
            with self.subTest(expected=expected):
                self.run_doc["attempts"][0]["status"] = status
                (self.root / "run.json").write_text(json.dumps(self.run_doc))
                response = self.cli(
                    "import",
                    "--build",
                    self.build,
                    "--revision",
                    self.args["revision"],
                    "--source",
                    "ci",
                    "--path",
                    "run.json",
                )
                self.assertEqual(json.loads(response.stdout)["result"], expected)
                self.assertEqual(response.returncode, code)

    def test_configured_run(self):
        import asyncio, importlib.util

        if not importlib.util.find_spec("mcp"):
            self.skipTest("MCP SDK required")
        self.adapter()
        asyncio.run(self.transport())

    async def transport(self):
        import os, sys
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from spydell.testing.history import history

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "spydell", "--root", str(self.root), "mcp"],
            env=dict(os.environ),
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            tools = {t.name: t for t in (await client.list_tools()).tools}
            self.assertTrue(tools["test_run"].annotations.openWorldHint)
            self.assertEqual(set(tools), {"ask", "execute", "show_interview", "test_run"})
            self.assertTrue(tools["ask"].annotations.readOnlyHint)
            self.assertFalse(tools["execute"].annotations.openWorldHint)
            for name, args in [
                ("execute", dict(arguments=self.args, operation="run")),
                ("test_run", dict(self.args, argv="bad")),
                ("test_run", dict(self.args, suite="other")),
            ]:
                self.assertTrue((await client.call_tool(name, args)).isError)
            self.assertEqual(history(self.project, self.state), [])
            response = await client.call_tool("test_run", self.args)
            self.assertFalse(response.isError, response)
            result = json.loads(response.content[0].text)
            self.assertEqual(result["state"], "completed")
            replay = json.loads(self.invoke().stdout)
            self.assertTrue(replay["replayed"])
            self.assertEqual(result["run_id"], replay["run_id"])
            self.run_doc = history(self.project, self.state)[0]["doc"]
            self.assertEqual(self.deliver()["result"], "duplicate")
            self.assertTrue(self.query("status", build=self.build)["complete"])
            self.assertEqual(len(history(self.project, self.state)), 1)
