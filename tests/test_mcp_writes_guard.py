"""An MCP grant is checked again after waiting for the project lock."""

import json
from pathlib import Path
from unittest.mock import patch

from spydell import mcp_access
from spydell.core import Reader
from spydell.mcp_catalog import REGISTRY
from spydell.mcp_adapter import dispatch

if __package__:
    from .test_execution import Sandbox
else:
    from test_execution import Sandbox


def configure(project, allow=(), deny=()):
    folder = Path.home() / ".local/state/spydell/mcp/access"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    identity = mcp_access.scope(project)
    f = folder / (identity + ".json")
    rules = {k: REGISTRY[mcp_access.RULES[k]].version for k in allow}
    f.write_text(
        json.dumps(
            dict(version=1, scope=identity, mode="custom", allow=rules, deny=list(deny))
        )
    )
    f.chmod(0o600)


class WriteAccess(Sandbox):
    def setUp(self):
        super().setUp()
        self.reader = Reader(self.project)
        self.params = dict(
            kind="task", path="openspec/changes/records/tasks.md", id="1.1"
        )
        self.grants = ["resource_edit.update.task"]

    def call(self, mode, **args):
        return dispatch(
            self.reader,
            "execute",
            dict(
                operation="resource_edit",
                arguments=dict(
                    change="records", resource=dict(self.params, mode=mode, **args)
                ),
            ),
        )

    def test_exact_grant_and_conflict(self):
        rev = self.call("read")["revision"]
        update = dict(revision=rev, replacements=[{"old": "Retry.", "new": "Changed."}])
        with self.assertRaisesRegex(ValueError, "access_denied"):
            self.call("update", **update)
        configure(self.project, self.grants)
        self.call("update", **update)
        with self.assertRaises(ValueError):
            self.call("update", **update)
        self.assertIn("Changed.", self.tasks.read_text())

    def test_revoke_after_preview(self):
        configure(self.project, self.grants)
        rev = self.call("read")["revision"]
        original = self.tasks.read_bytes()
        load = mcp_access.load

        def withdraw(project):
            previous = load(project)
            configure(project)
            return previous

        with (
            patch.object(mcp_access, "load", withdraw),
            self.assertRaisesRegex(ValueError, "access_denied"),
        ):
            self.call(
                "update", revision=rev, replacements=[{"old": "Retry.", "new": "Lost."}]
            )
        self.assertEqual(self.tasks.read_bytes(), original)
