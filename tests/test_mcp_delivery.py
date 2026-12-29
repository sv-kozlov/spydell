"""Client-side handoff and app-server events without model calls."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from spydell import assignments, mcp_access
from spydell.codex import Harness
from spydell.mcp_catalog import REGISTRY
from spydell.mcp_delivery import attach, metadata, step_for
from spydell.mcp_discovery import discover
from spydell.mcp_hints import reserve
from spydell.state import Project


def keys(view):
    return [h["operation"] for h in view.get("hints", [])]


class Delivery(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        home, root = base / "home", base / "repo"
        home.mkdir()
        root.mkdir()
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        self.reader = Mock(project=Project(root))
        self.anna = Harness(Mock(), "anna")
        self.boris = Harness(Mock(), "boris")
        self.policy = mcp_access.load(self.reader.project)

    def send(self, client, action, step, *, items=(), status="completed", compact=False, **extra):
        request = dict(change="records", task="1.1", goal="Review", action=action, **extra)
        if step is not None:
            request["step"] = step
        view = {
            "complete": True,
            "version": "v1",
            "mode": "full",
            "issues": [],
            "assignment": assignments.prepare(action, ["user"], "Task", [], True),
        }
        self.reader.call.return_value = view
        rpc = client.rpc
        rpc.request.return_value = {"turn": {"id": "a"}}
        events = [
            {
                "method": "item/completed",
                "params": {"threadId": client.thread, "turnId": "a", "item": item},
            }
            for item in items
        ]
        if compact:
            events.append({"method": "thread/compacted", "params": {"threadId": client.thread}})
        events.append(
            {
                "method": "turn/completed",
                "params": {"threadId": client.thread, "turn": {"id": "a", "status": status}},
            }
        )
        rpc.event.side_effect = events
        client.turn(self.reader, request)
        self.assertNotIn("step", self.reader.call.call_args.args[1])
        text = rpc.request.call_args.args[1]["input"][0]["text"]
        self.assertNotIn("spydell/hints", text)
        return json.loads(text.split("Поручение Spydell:\n")[1])

    def test_inspect_examples_follow_assignment(self):
        first = self.send(self.anna, "verify", "inspect")
        self.assertEqual(keys(first), ["report", "matrix", "action"])
        self.assertEqual(first["hints"][1]["arguments"], {"change": "records", "task": "1.1"})
        self.assertEqual(first["hints"][2]["arguments"], {"change": "records", "action": "verify"})
        second = self.send(self.anna, "verify", "inspect", build="B7")
        self.assertEqual(keys(second), ["summary"])
        self.assertEqual(second["hints"][0]["arguments"], {"change": "records", "build": "B7"})

    def page(self, **args):
        query = {"source": "catalog", **args}
        result = discover(query, self.policy.allowed, [self.policy.version, "page-session"])
        return {
            "id": "tool",
            "type": "mcpToolCall",
            "status": "completed",
            "server": "spydell",
            "tool": "ask",
            "arguments": query,
            "result": {
                "content": [{"type": "text", "text": json.dumps(result)}],
                "_meta": {**metadata("catalog", result), "spydell/page": "page-session"},
            },
        }

    def test_receiver_history(self):
        self.assertEqual(
            keys(self.send(self.anna, "plan", "queue")), ["next", "dependencies", "readiness"]
        )
        self.assertEqual(keys(self.send(self.anna, "implement", "readiness")), ["coverage"])
        self.assertEqual(
            keys(self.send(self.boris, "implement", "readiness")),
            ["readiness", "dependencies", "coverage"],
        )
        self.assertEqual(keys(self.send(self.boris, "plan", "queue")), ["next"])
        self.assertEqual(keys(self.send(self.anna, "plan", "assign")), ["context", "handoff"])
        for _ in range(5):
            self.assertNotIn("hints", self.send(self.anna, "plan", "queue"))

    def test_steps_and_anonymous(self):
        self.assertEqual(step_for("finish"), "finish.prerequisites")
        self.assertIsNone(step_for(None))
        self.assertEqual(self.send(self.anna, "plan", None)["catalog"], "catalog:plan")
        self.assertEqual(attach({}, "plan.queue", self.policy), {"catalog": "catalog:plan.queue"})
        for action, step in (("plan", "checks"), (None, "queue"), ("plan", "")):
            with self.assertRaisesRegex(ValueError, "invalid_arguments"):
                step_for(action, step)

    def test_invalid_before_reader(self):
        for args in ({"step": "checks"}, {"operation": "context", "step": "queue"}, {"step": None}):
            with self.assertRaisesRegex(ValueError, "invalid_arguments"):
                self.anna.turn(
                    self.reader,
                    dict(action="plan", change="records", task="1.1", goal="Review", **args),
                )
        self.reader.call.assert_not_called()
        self.anna.rpc.request.assert_not_called()

    def test_three_unseen(self):
        page = self.page(stage="spec", step="checks", limit=1)
        self.assertEqual(
            page["result"]["_meta"]["spydell/hints"], [["coverage", REGISTRY["coverage"].version]]
        )
        self.send(self.anna, "plan", "queue", items=[page])
        view = self.send(Harness(Mock(), "anna"), "spec", "checks")
        self.assertEqual(keys(view), ["matrix", "test.inventory", "test.plan"])
        self.assertFalse(any("schema" in x for x in view["hints"]))
        self.assertEqual(
            len(self.page(stage="spec", step="checks")["result"]["_meta"]["spydell/hints"]), 4
        )

    def test_metadata_is_not_text(self):
        page = self.page(operation="coverage")
        bad = self.page(operation="next")
        bad["result"]["_meta"] = page["result"]["_meta"]
        self.send(
            self.anna,
            "plan",
            None,
            items=[
                dict(page, server="another"),
                dict(page, status="failed"),
                bad,
                {"type": "agentMessage", "text": json.dumps(page)},
            ],
        )
        self.assertIn("coverage", keys(self.send(self.anna, "spec", "checks")))

    def test_cancelled_and_compacted(self):
        with self.assertRaises(ValueError):
            self.send(self.anna, "plan", "queue", status="failed")
        self.assertEqual(len(keys(self.send(self.anna, "plan", "queue", compact=True))), 3)
        self.assertEqual(len(keys(self.send(self.anna, "plan", "queue"))), 3)

    def test_hint_limit(self):
        target = "implement.readiness"
        original = {"blocked": {"1.2": ["reason1", "reason2"]}}
        with reserve("a", "b", "c") as delivery:
            view = attach(original, target, self.policy, delivery, blocked="dependencies")
            self.assertEqual(view["blocked"], original["blocked"])
            self.assertEqual(keys(view), ["dependencies"])
            delivery.confirm()
        with reserve("a", "b", "c") as delivery:
            self.assertEqual(
                attach(original, target, self.policy, delivery, blocked="dependencies"), original
            )
        self.assertEqual(attach({}, target, self.policy, blocked=False), {})

    def test_unavailable_and_denied(self):
        with reserve(self.policy.scope, "anna", "codex"):
            view = self.send(self.anna, "plan", "queue")
            self.assertEqual(view["catalog"], "catalog:plan.queue")
            self.assertNotIn("hints", view)
        self.assertEqual(
            keys(self.send(self.anna, "verify", "evidence")),
            ["test.report", "test.publish_preview"],
        )
        with reserve("a", "b", "c") as delivery:
            policy = mcp_access.Policy("a", deny=frozenset({"next"}))
            self.assertEqual(
                keys(attach({}, "plan.queue", policy, delivery)), ["dependencies", "readiness"]
            )

    def test_explicit_restore_and_multiple_pages(self):
        pages = [self.page(operation="next"), self.page(operation="dependencies")]
        self.send(self.anna, "verify", None, items=pages)
        self.assertEqual(keys(self.send(self.anna, "plan", "queue")), ["readiness"])
        restored = self.send(self.anna, "plan", "queue", restore_context=True)
        self.assertEqual(keys(restored), ["next", "dependencies", "readiness"])

    def test_missing_page_content(self):
        page = self.page(operation="coverage")
        page["result"]["content"] = [{"type": "text", "text": "{}"}]
        self.send(self.anna, "plan", None, items=[page])
        self.assertIn("coverage", keys(self.send(self.anna, "spec", "checks")))
