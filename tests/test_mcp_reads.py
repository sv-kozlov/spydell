"""Contract checks with the actual stdio client and no model calls."""

import asyncio
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from spydell.core import Reader
from spydell.mcp_adapter import dispatch

if __package__:
    from .test_execution import Sandbox
else:
    from test_execution import Sandbox


class Reads(Sandbox):
    def test_opt_in_bundle_preflight_reports_limits_and_rechecks_history(self):
        from spydell.bundle import create
        from spydell.state import StateError

        (self.root / "openspec/changes/demo").mkdir(parents=True, exist_ok=True)
        (self.root / "docs/.spydell").mkdir(parents=True, exist_ok=True)
        reader = Reader(self.project)

        def check(**arguments):
            return dispatch(reader, "execute", dict(operation="config.check", arguments=arguments))

        self.assertNotIn("bundle", check())
        scope = check(bundle=True)
        self.assertEqual(scope["planning"], str(self.root))
        self.assertEqual(scope["bundle"], dict(status="ok", max_resources=30, max_matrix_rows=30))
        path = self.root / "docs/link"
        path.symlink_to(self.root / "openspec")
        with self.assertRaisesRegex(StateError, "Ссылка в истории"):
            create(self.project, "demo", [{}], [])
        failed = check(bundle=True)["bundle"]
        self.assertEqual(failed["status"], "problem")
        self.assertIn("docs/link", failed["reason"])
        self.assertTrue(path.is_symlink())
        self.assertNotIn("bundle", check())

    def test_guide_delta_without_store(self):
        reader = Reader(self.project)
        query = dict(source="guide", question="engineering", action="verify",
                     session="one", recipient="anna", budget=100000)
        first = dispatch(reader, "ask", query)
        self.assertTrue(first["hits"])
        self.assertTrue(first["complete"])
        query["previous"] = first["version"]
        self.assertEqual(dispatch(reader, "ask", query)["mode"], "delta")
        query["recipient"] = "boris"
        self.assertEqual(dispatch(reader, "ask", query)["mode"], "full")

    def test_search_execution_split(self):
        reader = Reader(self.project)
        with self.assertRaisesRegex(ValueError, "invalid_arguments"):
            dispatch(reader, "ask", dict(question="Check it", operation="readiness"))
        with self.assertRaisesRegex(ValueError, "unknown_operation"):
            dispatch(
                reader,
                "execute",
                dict(operation="ask", arguments={"question": "Check it"}),
            )
        for key in ["ids.export", "config.check", "question_plan"]:
            args = (
                dict(plan={"groups": [{"difficulty": "simple"}]})
                if key == "question_plan"
                else {}
            )
            legacy = (
                reader.call("execute", dict(operation=key, **args))
                if args
                else reader.call(key.replace(".", "_"), {})
            )
            self.assertEqual(
                dispatch(reader, "execute", dict(operation=key, arguments=args)), legacy
            )

    def test_catalog_page_and_handoff(self):
        asyncio.run(self.wire())

    async def wire(self):
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "spydell", "--root", str(self.root), "mcp"],
            env=dict(os.environ),
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            response = await client.call_tool(
                "ask", dict(source="catalog", stage="plan", step="queue", limit=2)
            )
            self.assertFalse(response.isError, response)
            self.assertEqual(
                [x[0] for x in response.meta["spydell/hints"]], ["next", "dependencies"]
            )
            args = dict(
                action="plan",
                change="records",
                task="1.2",
                goal="Review queue",
                step="queue",
            )
            response = await client.call_tool(
                "execute", dict(operation="handoff", arguments=args)
            )
            self.assertFalse(response.isError, response)
            data = json.loads(response.content[0].text)
            self.assertEqual(data["catalog"], "catalog:plan.queue")
            self.assertNotIn("hints", data)
            response = await client.call_tool(
                "execute",
                dict(operation="handoff", arguments=dict(args, step="inspect")),
            )
            self.assertTrue(response.isError)
