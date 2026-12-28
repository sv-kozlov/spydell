import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from tests.mcp_baseline.fixtures import project

from spydell import mcp_access
from spydell.mcp_adapter import request_write_access
from spydell.state import Project


class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Project(Path(self.tmp.name).resolve())
        self.policy = mcp_access.Policy(mcp_access.scope(self.project))
        self.load = patch.object(mcp_access, "load", return_value=self.policy)
        self.save = patch.object(mcp_access, "save")
        self.load.start()
        self.saved = self.save.start()
        self.addCleanup(self.load.stop)
        self.addCleanup(self.save.stop)

    async def test_confirmation_grants_exact_rule(self):
        session = AsyncMock()
        session.elicit_form.return_value.action = "accept"
        session.elicit_form.return_value.content = {"confirm": True}
        self.assertTrue(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "requirement"}}, session))
        after = self.saved.call_args.args[2]
        self.assertEqual(set(after.allow), {"resource_edit.update.requirement"})
        self.assertIn("resource_edit.update.requirement", session.elicit_form.call_args.args[0])

    async def test_rejection_or_unavailable_client_changes_nothing(self):
        for action in ("decline", "cancel"):
            session = AsyncMock()
            session.elicit_form.return_value.action = action
            self.assertFalse(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session))
        session = AsyncMock()
        session.elicit_form.side_effect = RuntimeError("unsupported")
        self.assertFalse(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session))
        self.saved.assert_not_called()

    async def test_accept_without_explicit_true_changes_nothing(self):
        session = AsyncMock()
        session.elicit_form.return_value.action = "accept"
        for content in ({}, {"confirm": False}, {"confirm": "true"}, None):
            session.elicit_form.return_value.content = content
            self.assertFalse(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session))
        self.saved.assert_not_called()

    async def test_restricted_source_and_unsupported_client_do_not_prompt(self):
        session = AsyncMock()
        args = {"resource": {"mode": "update", "kind": "task"}}
        restricted = mcp_access.Policy(self.policy.scope, deny=frozenset({"resource_edit.read.task"}))
        with patch.object(mcp_access, "load", return_value=restricted):
            self.assertFalse(await request_write_access(self.project, "resource_edit", args, session))
        session.client_params.capabilities.elicitation = None
        self.assertFalse(await request_write_access(self.project, "resource_edit", args, session))
        session.elicit_form.assert_not_called()
        self.saved.assert_not_called()

    async def test_stale_snapshot_is_not_overwritten(self):
        session = AsyncMock()
        session.elicit_form.return_value.action = "accept"
        session.elicit_form.return_value.content = {"confirm": True}
        self.saved.side_effect = ValueError("stale snapshot")
        with self.assertRaisesRegex(ValueError, "stale snapshot"):
            await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session)

    async def test_explicit_deny_is_not_overridden(self):
        with patch.object(mcp_access, "load", return_value=mcp_access.Policy(self.policy.scope, deny=frozenset({"resource_edit"}))):
            session = AsyncMock()
            self.assertFalse(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session))
            session.elicit_form.assert_not_called()
            self.saved.assert_not_called()


class ApprovalTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_decline_then_accept_and_reuse_grant(self):
        source = Path(__file__).resolve().parents[1]
        with project("C", source) as (root, home, _):
            requests = []

            async def answer(context, params):
                requests.append(params)
                if len(requests) == 1:
                    return types.ElicitResult(action="decline")
                return types.ElicitResult(action="accept", content={"confirm": True})

            server = StdioServerParameters(
                command=sys.executable,
                args=["-m", "spydell", "--root", str(root), "mcp"],
                env={"HOME": str(home), "SPYDELL_TEST_HOME": str(home)},
                cwd=str(source),
            )
            request = {"operation": "project.init", "arguments": {}}
            async with stdio_client(server) as (r, w), ClientSession(r, w, elicitation_callback=answer) as client:
                await client.initialize()
                refused = await client.call_tool("execute", request)
                self.assertTrue(refused.isError)
                self.assertEqual(json.loads(refused.content[0].text)["code"], "access_denied")
                self.assertEqual(mcp_access.load(Project(root)).stamp, "absent")
                self.assertFalse((root / "docs/.spydell").exists())
                result = await client.call_tool("execute", request)
                self.assertFalse(result.isError, result.content)
                self.assertTrue((root / json.loads(result.content[0].text)["product_map"]).is_file())
                again = await client.call_tool("execute", request)
                self.assertEqual(json.loads(again.content[0].text)["created"], [])
                self.assertEqual(len(requests), 2)
                self.assertIn("project.init", requests[1].message)
                self.assertEqual(set(mcp_access.load(Project(root)).allow), {"project.init"})
