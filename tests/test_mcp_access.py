"""Owner policy, checked independently of the MCP dispatcher and the CLI."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import mcp_access as access
from spydell.mcp_catalog import REGISTRY
from spydell.state import Project


def resource(mode, kind="task"):
    return {"resource": {"mode": mode, "kind": kind}}


class Access(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        home = base / "home"
        home.mkdir()
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        self.folder = home / ".local/state/spydell/mcp/access"
        root = base / "repo"
        root.mkdir()
        self.project = Project(root)

    def test_absence_only_allows_reading_without_creating_state(self):
        policy = access.load(self.project)
        self.assertIsNone(policy.error)
        self.assertEqual(policy.mode, "read_only")
        self.assertFalse(policy.restricted)
        self.assertTrue(policy.allowed("test.publish_preview", {}))
        self.assertTrue(policy.allowed("resource_edit", resource("read")))
        for key in [
            "test.publish",
            "project.init",
            "test.import",
            "move.apply",
            "unknown",
        ]:
            self.assertFalse(policy.allowed(key, {}), key)
        self.assertFalse(policy.allowed("resource_edit", resource("update")))
        self.assertFalse(self.folder.exists())
        self.assertEqual(list(self.project.root.iterdir()), [])

    def configure(self, allow=(), deny=(), mode="custom"):
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        scope = access.scope(self.project)
        path = self.folder / (scope + ".json")
        data = {
            "version": 1,
            "scope": scope,
            "mode": mode,
            "allow": {
                k: REGISTRY[
                    "resource_edit" if k.startswith("resource_edit.") else k
                ].version
                for k in allow
            },
            "deny": list(deny),
        }
        path.write_text(json.dumps(data))
        path.chmod(0o600)
        return path

    def test_exact_grants_denials_and_mode(self):
        allow = ["test.publish", "resource_edit.update.task"]
        deny = ["test.report", "ids.export"]
        for mode in ("custom", "read_only"):
            self.configure(allow, deny, mode)
            policy = access.load(self.project)
            self.assertTrue(policy.restricted)
            self.assertTrue(policy.allowed("test.status", {}))
            self.assertTrue(policy.allowed("resource_edit", resource("read")))
            self.assertFalse(policy.allowed("test.publish", {}))
            self.assertEqual(
                policy.allowed("resource_edit", resource("update")), mode == "custom"
            )
            for key in ["ids.export", "test.report", "test.import", "move.apply"]:
                self.assertFalse(policy.allowed(key, {}))
            for bad in [
                resource("update", "requirement"),
                resource("update", "qa"),
                resource("other"),
                {},
                resource("read", "other"),
            ]:
                self.assertFalse(policy.allowed("resource_edit", bad))
        for rule in [
            "resource_edit",
            "resource_edit.update",
            "resource_edit.update.task",
        ]:
            self.configure(allow, [rule])
            policy = access.load(self.project)
            self.assertFalse(policy.allowed("resource_edit", resource("update")))
            self.assertTrue(policy.allowed("test.publish", {}))
            self.assertEqual(policy.restricted, rule == "resource_edit")

    def test_bad_settings_fail_closed_but_catalog_stays_available(self):
        path = self.configure(["test.publish"])
        good = json.loads(path.read_text())
        for fields in [
            {"scope": "other"},
            {"version": True},
            {"version": 2},
            {"mode": "all"},
            {"deny": ["test_run"]},
            {"allow": {"execute": "*"}},
            {"allow": []},
            {"deny": ["test.report"] * 2},
            {"unknown": []},
            {"deny": [{}]},
        ]:
            with self.subTest(fields=fields):
                path.write_text(json.dumps({**good, **fields}))
                self.check_damaged()
        for text in ["{", "[]", '{"version":1,' + json.dumps(good)[1:]]:
            path.write_text(text)
            self.check_damaged()
            self.assertEqual(path.read_text(), text)

    def check_damaged(self):
        policy = access.load(self.project)
        self.assertIn("mcp-access show", policy.error or "")
        self.assertTrue(policy.restricted)
        self.assertTrue(policy.allowed("catalog", {}))
        for key in ["ask", "test.publish_preview", "test.publish", "summary"]:
            self.assertFalse(policy.allowed(key, {}))

    def test_revision_and_scope_change(self):
        path = self.configure(["test.publish"])
        original = access.load(self.project)
        self.assertTrue(original.allowed("test.publish", {}))
        self.assertTrue(original.allowed("test_run", {}))
        changed = json.loads(path.read_text())
        changed["allow"]["test.publish"] = "a" * 16
        path.write_text(json.dumps(changed))
        current = access.load(self.project)
        self.assertNotEqual(original.version, current.version)
        self.assertFalse(current.allowed("test.publish", {}))
        self.assertTrue(current.allowed("test.publish_preview", {}))
        root = self.project.root
        for other in [Project(root, store="other"), Project(root.parent / "home")]:
            self.assertNotEqual(original.scope, access.scope(other))
        root.rename(root.parent / "saved")
        root.mkdir()
        self.assertNotEqual(original.scope, access.scope(self.project))
        self.assertFalse(access.load(self.project).allowed("test.publish", {}))

    def test_no_links_and_private_local_files(self):
        path = self.configure(["test.publish"])
        path.chmod(0o644)
        self.check_damaged()
        path.chmod(0o600)
        self.folder.chmod(0o755)
        self.check_damaged()
        self.folder.chmod(0o700)
        moved = path.rename(self.folder / "other")
        path.symlink_to(moved)
        self.check_damaged()
        path.unlink()
        path.hardlink_to(moved)
        self.check_damaged()
        path.unlink()
        path.symlink_to(self.folder / "absent")
        self.check_damaged()
        path.unlink()
        self.folder.rename(self.folder.with_name("saved"))
        self.folder.symlink_to(self.folder.with_name("saved"))
        self.check_damaged()
        with patch.dict(os.environ, HOME=str(self.project.root)):
            self.check_damaged()

    def test_locked_refreshes_access_after_another_process_revokes(self):
        import subprocess
        import sys

        path = self.configure(["test.publish"])
        with access.locked(self.project) as current:
            self.assertTrue(current.allowed("test.publish", {}))
            code = """from spydell.mcp_access import locked
from spydell.state import Project
from pathlib import Path
import sys
print('ready',flush=True)
with locked(Project(Path(sys.argv[1]))) as policy:
    print(policy.allowed("test.publish",{}),flush=True)
"""
            process = subprocess.Popen(
                [sys.executable, "-c", code, str(self.project.root)],
                stdout=subprocess.PIPE,
                text=True,
            )
            self.addCleanup(process.kill)
            self.assertEqual(process.stdout.readline(), "ready\n")
            with self.assertRaises(subprocess.TimeoutExpired):
                process.wait(timeout=0.15)
            revoked = json.loads(path.read_text())
            revoked["deny"] = ["test.publish"]
            path.write_text(json.dumps(revoked))
        result, _ = process.communicate(timeout=5)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(result, "False\n")

    def test_inaccessible_home_is_not_a_clean_policy(self):
        with patch.dict(os.environ, HOME=str(self.folder.parent / "missing")):
            self.check_damaged()

    def test_replacing_file_invalidates_the_snapshot(self):
        path = self.configure(["test.publish"])
        before = access.load(self.project)
        new_file = path.with_suffix(".new")
        new_file.write_bytes(path.read_bytes())
        new_file.chmod(0o600)
        new_file.replace(path)
        after = access.load(self.project)
        self.assertNotEqual(before.version, after.version)
        self.assertEqual(after.version, access.load(self.project).version)
