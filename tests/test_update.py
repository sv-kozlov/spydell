import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import install
from spydell.doctor import SKILLS


class Update(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.project = root / "project"
        self.project.mkdir()
        self.skills = root / "skills"
        self.old = self.skills / "spydell-triz"
        self.old.mkdir(parents=True)
        (self.old / "SKILL.md").write_text("baseline")
        self.backup = root / "backup"
        expected = hashlib.sha256(
            json.dumps(install.tree_hashes(self.old), sort_keys=True).encode()
        ).hexdigest()
        scoped = patch.dict(install.LEGACY, triz=expected)
        scoped.start()
        self.addCleanup(scoped.stop)
        self.args = [
            "--replace",
            "--retire",
            "triz",
            "--check-root",
            str(self.project),
            "--isolation-verified",
        ]

    def invoke(self, *args):
        argv = [
            "install.py",
            "--skills-dir",
            str(self.skills),
            "--backup-dir",
            str(self.backup),
            *args,
        ]
        with patch.object(sys, "argv", argv), patch("builtins.print"):
            install.main()

    def test_conflict_after_transition_is_preserved(self):
        self.invoke(*self.args, "--dry-run")
        self.assertTrue(self.old.exists())
        self.assertFalse(self.backup.exists())
        self.invoke(*self.args)
        self.assertFalse(self.old.exists())
        self.assertEqual({p.parent.name for p in self.skills.glob("*/SKILL.md")}, set(SKILLS))
        self.assertTrue((self.skills / "spydell-plan/SKILL.md").is_file())
        (backup,) = self.backup.iterdir()
        primary = self.skills / "spydell/SKILL.md"
        text = primary.read_text()
        primary.write_text("owner edits")
        with self.assertRaisesRegex(ValueError, "Conflict"):
            self.invoke("--restore", backup.name)
        self.assertFalse(self.old.exists())
        self.assertEqual(primary.read_text(), "owner edits")
        primary.write_text(text)
        (self.project / "tasks.md").write_text("- [x] 1.1")
        self.invoke("--restore", backup.name)
        self.assertEqual((self.old / "SKILL.md").read_text(), "baseline")
        self.assertFalse(primary.exists())
        self.assertEqual((self.project / "tasks.md").read_text(), "- [x] 1.1")
        self.invoke(*self.args)

    def test_unverified_or_custom_legacy_tree_cannot_be_retired(self):
        with self.assertRaisesRegex(ValueError, "coverage-unknown"):
            self.invoke(*self.args[:-1])
        rules = self.project / "AGENTS.md"
        rules.write_text("Use spydell-triz")
        with self.assertRaisesRegex(ValueError, "legacy-dependencies"):
            self.invoke(*self.args)
        rules.write_text("Use Spydell")
        (self.old / "custom").write_text("user")
        with self.assertRaisesRegex(ValueError, "Modified legacy"):
            self.invoke(*self.args)
        self.assertFalse(self.backup.exists())

    def test_owner_edit_during_automatic_recovery(self):
        primary = self.skills / "spydell/SKILL.md"
        original = install.publish

        def fail_later(source, target, *args):
            if target.name == "spydell-architecture":
                primary.write_text("owner edits")
                raise OSError("interrupted")
            return original(source, target, *args)

        with (
            patch.object(install, "publish", side_effect=fail_later),
            self.assertRaisesRegex(ValueError, "Rollback conflict"),
        ):
            self.invoke(*self.args)
        self.assertEqual(primary.read_text(), "owner edits")
        self.assertTrue(self.old.exists())

    def test_process_stopped_between_directory_renames(self):
        before = self.skills / "spydell"
        before.mkdir()
        (before / "SKILL.md").write_text("previous")
        self.invoke(*self.args)
        (backup,) = self.backup.iterdir()
        stage = install.workspace(before, backup)
        stage.mkdir()
        (stage / "old").mkdir()
        (stage / "old/SKILL.md").write_text("previous")
        before.rename(stage / "new")
        self.invoke("--restore", backup.name)
        self.assertEqual((before / "SKILL.md").read_text(), "previous")
        self.assertTrue(self.old.exists())

    def test_owner_only_config_and_backup_permissions(self):
        path = self.project / "openspec/config.yaml"
        path.parent.mkdir()
        original = "schema: spydell\n"
        path.write_text(original)
        path.chmod(0o600)
        args = ["--project-only", "--project", str(self.project)]
        self.invoke(*args)
        (backup,) = self.backup.iterdir()
        self.assertEqual(backup.stat().st_mode & 0o777, 0o700)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotEqual(path.read_text(), original)
        self.invoke(*args, "--restore", backup.name)
        self.assertEqual(path.read_text(), original)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_owner_edit_after_restore_planning(self):
        path = self.project / "openspec/config.yaml"
        path.parent.mkdir()
        path.write_text("schema: spydell\n")
        args = ["--project-only", "--project", str(self.project)]
        self.invoke(*args)
        (backup,) = self.backup.iterdir()
        original = install.restore_plan

        def edit(*params):
            result = original(*params)
            path.write_text("context: owner latest rules\n")
            return result

        with (
            patch.object(install, "restore_plan", side_effect=edit),
            self.assertRaisesRegex(ValueError, "Concurrent"),
        ):
            self.invoke(*args, "--restore", backup.name)
        self.assertEqual(path.read_text(), "context: owner latest rules\n")
