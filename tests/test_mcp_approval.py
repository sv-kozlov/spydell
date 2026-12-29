import json
import subprocess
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

    async def test_confirmation_grants_project_access(self):
        session = AsyncMock()
        session.elicit_form.return_value.action = "accept"
        session.elicit_form.return_value.content = {"confirm_full": True}
        self.assertTrue(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "requirement"}}, session))
        after = self.saved.call_args.args[2]
        self.assertEqual(after.mode, "full")
        self.assertEqual(after.allow, {})
        self.assertEqual(mcp_access.effective(after), set(mcp_access.RULES))
        message, schema = session.elicit_form.call_args.args
        self.assertIn(str(self.project.root), message)
        self.assertIn("во всех сессиях до отзыва", message)
        self.assertEqual(schema["required"], ["confirm_full"])
        self.assertIn("resource_edit.update.requirement", message)

    async def test_custom_upgrades_only_with_consent_and_preserves_rules(self):
        current = mcp_access.preview(self.policy, "allow", "resource_edit.update.task")
        current = mcp_access.preview(current, "deny", "move.apply")
        session = AsyncMock()
        session.elicit_form.return_value.action = "accept"
        session.elicit_form.return_value.content = {"confirm_full": True}
        with patch.object(mcp_access, "load", return_value=current):
            self.assertTrue(await request_write_access(self.project, "project.init", {}, session))
        after = self.saved.call_args.args[2]
        self.assertEqual(after.mode, "full")
        self.assertEqual(after.allow, current.allow)
        self.assertFalse(after.allowed("move.apply", {}))
        self.assertIn("move.apply", session.elicit_form.call_args.args[0])

    async def test_dashboard_confirmation_names_the_server_and_browser(self):
        session = AsyncMock()
        session.elicit_form.return_value.action = "accept"
        session.elicit_form.return_value.content = {"confirm_full": True}
        self.assertTrue(await request_write_access(self.project, "dashboard.open", {}, session))
        self.assertEqual(self.saved.call_args.args[2].mode, "full")
        prompt = session.elicit_form.call_args.args[0]
        self.assertIn("HTTP-сервер", prompt)
        self.assertIn("браузер", prompt)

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
        for content in ({}, {"confirm": True}, {"confirm_full": False}, {"confirm_full": "true"}, None):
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
        session.elicit_form.return_value.content = {"confirm_full": True}
        self.saved.side_effect = ValueError("stale snapshot")
        with self.assertRaisesRegex(ValueError, "stale snapshot"):
            await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session)

    async def test_explicit_deny_is_not_overridden(self):
        with patch.object(mcp_access, "load", return_value=mcp_access.Policy(self.policy.scope, deny=frozenset({"resource_edit"}))):
            session = AsyncMock()
            self.assertFalse(await request_write_access(self.project, "resource_edit", {"resource": {"mode": "update", "kind": "task"}}, session))
            session.elicit_form.assert_not_called()
            self.saved.assert_not_called()


# Count calls independently of project.init's idempotent output.
_COUNT_INIT = """
from pathlib import Path
import sys
from spydell import initialize
from spydell.cli import main
counter = Path(sys.argv.pop(1))
original = initialize.initialize
def counted(project):
    with counter.open("a") as out:
        out.write("1")
    return original(project)
initialize.initialize = counted
raise SystemExit(main())
"""


class ApprovalTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_decline_then_accept_and_reuse_grant(self):
        source = Path(__file__).resolve().parents[1]
        with project("C", source) as (root, home, _):
            requests = []
            counter = home / "init.calls"
            other = root.parent / "other"
            other.mkdir()
            worktree = root.parent / "worktree"
            for args in (["init"], ["add", "openspec"], ["-c", "user.name=QA", "-c",
                         "user.email=qa@example.org", "commit", "-m", "Учебный проект"],
                         ["worktree", "add", "--detach", str(worktree)]):
                subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

            async def answer(context, params):
                requests.append(params)
                if len(requests) == 1:
                    return types.ElicitResult(action="decline")
                return types.ElicitResult(action="accept", content={"confirm_full": True})

            server = StdioServerParameters(
                command=sys.executable,
                args=["-c", _COUNT_INIT, str(counter), "--root", str(root), "mcp"],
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
                self.assertFalse(counter.exists())
                result = await client.call_tool("execute", request)
                self.assertFalse(result.isError, result.content)
                self.assertTrue((root / json.loads(result.content[0].text)["product_map"]).is_file())
                self.assertEqual(counter.read_text(), "1")
                for neighbor in (worktree, other):
                    self.assertEqual(mcp_access.load(Project(neighbor)).mode, "read_only")
                again = await client.call_tool("execute", request)
                self.assertEqual(json.loads(again.content[0].text)["created"], [])
                self.assertEqual(len(requests), 2)
                self.assertIn("project.init", requests[1].message)
                self.assertEqual(mcp_access.load(Project(root)).mode, "full")

            async with stdio_client(server) as (r, w), ClientSession(r, w, elicitation_callback=answer) as client:
                await client.initialize()
                result = await client.call_tool("execute", request)
                self.assertFalse(result.isError, result.content)
                self.assertEqual(len(requests), 2)

    async def test_history_record_requires_consent_before_first_write(self):
        from spydell import events

        source = Path(__file__).resolve().parents[1]
        with project("C", source) as (root, home, _):
            topic = root / "docs/.spydell/topic"
            topic.mkdir(parents=True)
            event = events.prepare(dict(initiative="topic", kind="implementation", summary="Сохранили формат",
                                        refs=[dict(kind="task", change="demo", id="1.1")]))
            target = root / events.location(event)
            prompts = []

            async def answer(context, params):
                prompts.append(params.message)
                if len(prompts) == 1:
                    return types.ElicitResult(action="cancel")
                return types.ElicitResult(action="accept", content={"confirm_full": True})

            server = StdioServerParameters(
                command=sys.executable, args=["-m", "spydell", "--root", str(root), "mcp"],
                env={"HOME": str(home), "SPYDELL_TEST_HOME": str(home)}, cwd=str(source),
            )
            request = {"operation": "history.record", "arguments": {"event": event}}
            async with stdio_client(server) as (r, w), ClientSession(r, w, elicitation_callback=answer) as client:
                await client.initialize()
                refused = await client.call_tool("execute", request)
                self.assertTrue(refused.isError)
                self.assertEqual(len(prompts), 1, refused.content)
                self.assertIn("history.record", prompts[0])
                self.assertFalse(target.exists())
                self.assertEqual(mcp_access.load(Project(root)).stamp, "absent")
                for created in (True, False):
                    result = await client.call_tool("execute", request)
                    self.assertFalse(result.isError, result.content)
                    self.assertIs(json.loads(result.content[0].text)["created"], created)
                    self.assertEqual(events.decode(events.location(event), target.read_bytes()), event)
                self.assertEqual(len(prompts), 2)
