"""Owner CLI with real terminals and isolated working copies."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import mcp_access
from spydell.state import Project


class OwnerCLI(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        home = base / "home"
        home.mkdir()
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        self.folder = home / ".local/state/spydell/mcp/access"
        root = base / "source"
        planning = base / "plans"
        root.mkdir()
        planning.mkdir()
        self.project = Project(root, planning, "local")
        self.cmd = [
            sys.executable,
            "-m",
            "spydell",
            "--root",
            str(root),
            "--planning-root",
            str(planning),
            "--store",
            "local",
            "mcp-access",
        ]

    def call(self, *args):
        return subprocess.run(
            [*self.cmd, *args],
            check=False,
            text=True,
            input="yes\n",
            capture_output=True,
            timeout=10,
        )

    def test_show_and_noninteractive_refusal(self):
        result = self.call("show")
        self.assertEqual(result.returncode, 0, result.stderr)
        for word in [
            str(self.project.root),
            str(self.project.planning),
            "local",
            "read_only",
            "test.publish_preview",
            "test.publish",
        ]:
            self.assertIn(word, result.stdout)
        self.assertNotEqual(self.call("allow", "test.publish").returncode, 0)
        self.assertFalse(self.folder.exists())

    def dialog(self, *args, answer="yes", before_answer=None, expected=0):
        import errno
        import pty
        import select

        master, slave = pty.openpty()
        text = bytearray()
        try:
            with subprocess.Popen(
                [*self.cmd, *args], stdin=slave, stdout=slave, stderr=slave
            ) as proc:
                os.close(slave)
                try:
                    sent = False
                    while select.select([master], [], [], 8)[0]:
                        try:
                            chunk = os.read(master, 4096)
                        except OSError as exc:
                            if exc.errno != errno.EIO:
                                raise
                            break
                        if not chunk:
                            break
                        text.extend(chunk)
                        if not sent and b"[yes/no]" in text:
                            if before_answer:
                                before_answer()
                            os.write(master, (answer + "\n").encode())
                            sent = True
                    self.assertEqual(proc.wait(timeout=2), expected, text.decode())
                    self.assertTrue(sent, text.decode())
                finally:
                    if proc.poll() is None:
                        proc.kill()
        finally:
            os.close(master)
        return text.decode()

    def test_owner_confirms_one_grant_or_cancels(self):
        name = "resource_edit.update.task"
        preview = self.dialog("allow", name, answer="no", expected=1)
        self.assertIn("read_only → custom", preview)
        self.assertIn("+ " + name, preview)
        self.assertIn(
            "Агент сможет изменять существующие задачи в этом проекте.", preview
        )
        self.assertIn("mcp-access deny resource_edit.update.task", preview)
        self.assertIn("--planning-root", preview)
        self.assertIn("no — оставить права без изменений", preview)
        self.assertIn("yes — применить", preview)
        self.assertFalse(self.folder.exists())
        self.dialog("allow", name)
        current = mcp_access.load(self.project)
        self.assertEqual(current.mode, "custom")
        self.assertTrue(
            current.allowed(
                "resource_edit", {"resource": {"kind": "task", "mode": "update"}}
            )
        )
        self.assertFalse(
            current.allowed(
                "resource_edit", {"resource": {"kind": "qa", "mode": "update"}}
            )
        )
        self.assertFalse(current.allowed("test.publish", {}))
        self.assertEqual(list(self.project.planning.iterdir()), [])

    def test_full_is_local_reversible_and_keeps_exceptions(self):
        self.assertNotEqual(self.call("mode", "full").returncode, 0)
        self.dialog("mode", "full", answer="no", expected=1)
        self.assertFalse(self.folder.exists())
        self.dialog("allow", "test.record")
        self.dialog("deny", "resource_edit.update.task")
        preview = self.dialog("mode", "full")
        self.assertIn("custom → full", preview)
        self.assertIn("во всех сессиях", preview)
        self.assertIn("Режим full", self.call("show").stdout)
        policy = mcp_access.load(self.project)
        self.assertTrue(policy.allowed("move.apply", {}))
        self.assertFalse(policy.allowed("task.complete", {}))
        self.assertFalse(policy.allowed("unknown", {}))
        self.assertFalse(policy.allowed("resource_edit", {"resource": {"mode": "bad", "kind": "qa"}}))
        root, plans = self.project.root, self.project.planning
        other = root.parent / "other"
        other.mkdir()
        for project in (Project(other, plans, "local"), Project(root, root, "local"), Project(root, plans)):
            self.assertEqual(mcp_access.load(project).mode, "read_only")
        self.dialog("allow", "resource_edit.update.task")
        self.assertTrue(mcp_access.load(self.project).allowed("move.apply", {}))
        self.dialog("mode", "read_only")
        self.assertFalse(mcp_access.load(self.project).allowed("test.record", {}))
        self.dialog("mode", "custom")
        policy = mcp_access.load(self.project)
        self.assertTrue(policy.allowed("test.record", {}))
        self.assertFalse(policy.allowed("move.apply", {}))

    def test_suspend_restore_revoke_and_remove_rules(self):
        self.dialog("allow", "test.publish")
        path = next(self.folder.glob("*.json"))
        with path.open() as old:
            self.assertIn("- ", self.dialog("deny", "test.report"))
            self.assertNotEqual(os.fstat(old.fileno()).st_ino, path.stat().st_ino)
            self.assertIn("test.publish", old.read())
        text = self.dialog("mode", "read_only")
        self.assertNotIn("- test.publish", text)
        self.assertFalse(mcp_access.load(self.project).allowed("test.report", {}))
        text = self.dialog("allow", "test.record", answer="no", expected=1)
        self.assertIn("+ test.record", text)
        self.assertNotIn("+ test.publish", text)
        self.assertNotIn("+ test.publish", self.dialog("mode", "custom"))
        self.dialog("deny", "test.publish")
        self.assertNotIn("test.publish", mcp_access.load(self.project).allow)
        self.dialog("remove", "test.publish")
        self.dialog("remove", "test.report")
        restored = mcp_access.load(self.project)
        self.assertTrue(restored.allowed("test.report", {}))
        self.assertFalse(restored.allowed("test.publish", {}))
        self.assertFalse(restored.deny)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(list(self.folder.glob("*.tmp")))

    def test_second_terminal_wins_during_dialog(self):
        def other_owner():
            self.dialog("deny", "test.report")

        response = self.dialog(
            "allow", "test.publish", before_answer=other_owner, expected=2
        )
        self.assertIn("изменились", response)
        current = mcp_access.load(self.project)
        self.assertEqual(current.deny, {"test.report"})
        self.assertFalse(current.allowed("test.publish", {}))

    def test_switching_the_selected_root_cancels_the_grant(self):
        root = self.project.root
        link = root.parent / "link"
        link.symlink_to(root)
        self.cmd[self.cmd.index(str(root))] = str(link)

        def switch():
            other = root.parent / "other"
            other.mkdir()
            link.unlink()
            link.symlink_to(other)

        self.dialog("allow", "test.publish", before_answer=switch, expected=2)
        self.assertFalse(list(self.folder.glob("*.json")))

    def test_mcp_cannot_manage_policy(self):
        from spydell.mcp_adapter import RequestError, resolve

        for key in ["mcp-access", "allow", "deny", "mode", "remove"]:
            with self.assertRaises(RequestError):
                resolve("execute", {"operation": key, "arguments": {}})
        self.assertFalse(self.folder.exists())
