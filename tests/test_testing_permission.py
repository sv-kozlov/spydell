"""Local permission boundary for strengthen-testing 7.1."""

import hashlib
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from spydell.testing.history import scope
from spydell.testing.plan import digest
from spydell.testing.store import load
from tests.test_testing_history import HistoryProject


class PermissionProject(HistoryProject):
    def setUp(self):
        super().setUp()
        self.project = self.reader.project
        self.state = load(self.project, self.change)
        self.args = dict(
            change=self.change,
            revision=self.state["revision"],
            build=self.build,
            suite="regression",
            environment="lab-chromium",
            request_id="request-42",
        )
        self.script = self.root / "adapter.py"
        self.script.write_text("raise AssertionError('must not run at authorization')")
        self.profile = dict(
            schema="spydell.runner/v1",
            scope=scope(self.project, self.state),
            operation="run",
            revision=self.args["revision"],
            build=self.build,
            versions=self.run_doc["versions"].copy(),
            channels=["cli", "mcp"],
            actor="qa",
            suite="regression",
            environment="lab-chromium",
            target="lab",
            resource="notes-author",
            runners=["browser-cases", "web-tests"],
            setup=["empty-author", "drop-ack"],
            cleanup=["reset-author"],
            isolation="reviewed_python",
            network="local",
            variables=[],
            adapter="adapter.py",
            python=str(Path(sys.executable).resolve()),
            timeout_seconds=5,
            output_bytes=65536,
        )
        self.allow()

    def allow(self):
        self.profile["sha256"] = hashlib.sha256(self.script.read_bytes()).hexdigest()
        self.write_policy()

    def write_policy(self, pin=None):
        config = dict(
            builds={self.build: self.run_doc["versions"]},
            run=dict(profile=self.profile, digest=pin or digest(self.profile)),
        )
        path = self.home / "policy.json"
        path.write_text(json.dumps({"projects": {str(self.root): config}}))
        path.chmod(0o600)

    def grant(self, channel="cli", **overrides):
        from spydell.testing.permission import authorize

        return authorize(
            self.project, self.state, dict(self.args, **overrides), channel
        )


class Permission(PermissionProject):
    def test_deny_unknown(self):
        with patch("subprocess.Popen") as popen:
            for field in ("argv", "env", "path", "trusted", "operation", "actor"):
                with (
                    self.subTest(field=field),
                    self.assertRaisesRegex(ValueError, field),
                ):
                    with self.grant(**{field: "run"}):
                        self.fail()
            for field in ("revision", "build", "suite", "change", "environment"):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    with self.grant(**{field: "other"}):
                        self.fail()
            (self.home / "policy.json").unlink()
            with self.assertRaisesRegex(ValueError, "permission_denied"):
                with self.grant():
                    self.fail()
            popen.assert_not_called()

    def test_configured_run(self):
        from spydell.testing.permission import check_snapshot

        with patch("subprocess.Popen") as popen:
            for channel in ("cli", "mcp"):
                with self.grant(channel) as grant:
                    self.assertEqual(grant["setup"], ["empty-author", "drop-ack"])
                    self.assertEqual(grant["cleanup"], ["reset-author"])
                    self.assertEqual(grant["resource"], "notes-author")
                    self.assertEqual(len(grant["rows"]), 2)
                    self.assertEqual(grant["env"], {})
                    snapshot = grant["snapshot"]
                    self.assertEqual(grant["argv"][-1], str(snapshot))
                    self.assertFalse(snapshot.stat().st_mode & 0o222)
                    self.assertFalse(snapshot.parent.stat().st_mode & 0o222)
                    self.assertTrue(grant["cwd"].is_relative_to(self.home))
                    self.assertFalse(grant["cwd"].is_relative_to(snapshot.parent))
                    check_snapshot(grant)
                self.assertFalse(snapshot.exists())
                self.assertFalse(grant["cwd"].exists())
            popen.assert_not_called()

    def test_closed_profile(self):
        for key, value, reason in [
            ("actor", "", "actor"),
            ("scope", "other", "scope"),
            ("channels", ["mcp"], "channel"),
            ("channels", "cli", "channel"),
            ("operation", "import", "operation"),
            ("target", "production", "target"),
            ("target", "remote", "external_lease_required"),
            ("isolation", "none", "runner_unavailable"),
            ("python", "/bin/sh", "runner_unavailable"),
            ("network", "any", "network"),
            ("versions", {"web": "w19"}, "version"),
            ("runners", ["web-tests"], "runner"),
            ("setup", [], "setup"),
            ("cleanup", ["other"], "cleanup"),
            ("resource", "other", "resource"),
            ("timeout_seconds", True, "timeout_seconds"),
            ("output_bytes", -1, "output_bytes"),
            ("variables", ["PATH"], "variables"),
            ("shell", True, "shell"),
        ]:
            with self.subTest(key=key):
                before = self.profile.copy()
                self.profile[key] = value
                self.allow()
                with self.assertRaisesRegex(ValueError, reason):
                    with self.grant():
                        self.fail()
                self.profile = before

    def test_changed_profile_and_private_policy(self):
        pin = digest(self.profile)
        self.profile["timeout_seconds"] += 1
        self.write_policy(pin)
        with self.assertRaisesRegex(ValueError, "profile_changed"):
            with self.grant():
                self.fail()
        self.allow()
        (self.home / "policy.json").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "private_policy_required"):
            with self.grant():
                self.fail()

    def test_snapshot_is_independent_and_rechecked(self):
        from spydell.testing.permission import check_snapshot

        with self.grant() as grant:
            original = self.script.read_bytes()
            self.script.write_text("print('changed')")
            check_snapshot(grant)
            snapshot = grant["snapshot"]
            self.assertEqual(snapshot.read_bytes(), original)
            snapshot.chmod(0o600)
            snapshot.write_text("print('changed')")
            snapshot.chmod(0o400)
            with self.assertRaisesRegex(ValueError, "snapshot_unavailable"):
                check_snapshot(grant)
        with self.assertRaisesRegex(ValueError, "snapshot_unavailable"):
            with self.grant():
                self.fail()
        original_path = self.root / "other.py"
        original_path.write_bytes(original)
        self.script.unlink()
        self.script.symlink_to(original_path)
        with self.assertRaises(ValueError):
            with self.grant():
                self.fail()

    def test_only_named_adapter_variables(self):
        name = "SPYDELL_ADAPTER_TOKEN"
        self.profile["variables"] = [name]
        self.allow()
        with patch.dict(os.environ, {name: "value", "OTHER": "private"}):
            with self.grant() as grant:
                self.assertEqual(grant["env"], {name: "value"})

    def test_catalog_target_denied(self):
        self.catalog["environments"]["lab-chromium"]["target"] = "production"
        self.save()
        self.state = load(self.project, self.change)
        self.args["revision"] = self.profile["revision"] = self.state["revision"]
        self.allow()
        with self.assertRaisesRegex(ValueError, "target"):
            with self.grant():
                self.fail()

    def test_revoked_after_authorization(self):
        from spydell.testing.permission import check_snapshot

        with self.grant() as grant:
            (self.home / "policy.json").unlink()
            with self.assertRaisesRegex(ValueError, "permission_denied"):
                check_snapshot(grant)
        self.allow()
        with self.grant() as grant:
            self.run_doc["versions"]["api"] = "a10"
            self.write_policy()
            with self.assertRaisesRegex(ValueError, "version_mismatch"):
                check_snapshot(grant)
