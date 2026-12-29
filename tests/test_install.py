"""Exercise installation effects in temporary directories, never real agent homes."""

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import yaml


ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    """Check repeatability, configuration preservation, conflicts and rollback."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="spydell-install-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.skills = self.base / "agent-skills"
        self.project = self.base / "project"
        self.project.mkdir()
        self.backups = self.base / "backups"

    def invoke(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(ROOT / "install.py"), "--skills-dir", str(self.skills),
             "--backup-dir", str(self.backups), *map(str, args)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def test_dry_run_and_repeat_install(self):
        self.invoke("--dry-run")
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.backups.exists())
        self.invoke()
        expected = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}
        self.assertEqual({p.parent.name for p in self.skills.glob("*/SKILL.md")}, expected)
        before = {p.relative_to(self.skills): p.read_bytes() for p in self.skills.rglob("*") if p.is_file()}
        result = self.invoke()
        self.assertIn("no changes", result.stdout)
        after = {p.relative_to(self.skills): p.read_bytes() for p in self.skills.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_standalone_manual_links(self):
        import re

        self.invoke()
        targets = set()
        for file in self.skills.rglob("*.md"):
            for name in re.findall(r"\]\(((?:[^)#\s]*/)?(?:reader|review|dashboard-data|testing[\w-]*)\.md)(?:#[^)]*)?\)", file.read_text()):
                target = (file.parent / name).resolve()
                self.assertTrue(target.is_relative_to(self.skills.resolve()), (file, name))
                self.assertTrue(target.is_file(), (file, name))
                targets.add(target.name)
        self.assertTrue({"reader.md", "review.md", "dashboard-data.md", "testing.md"} <= targets, targets)
        reader = (self.skills / "spydell/docs/reader.md").read_text()
        self.assertIn('`[Карта](.spydell/experience/map.md "spydell:nav")`', reader)
        for link in ("../INSTALL.md", "../evals/", "experience.md", "architecture/spydell/README.md"):
            self.assertNotIn("](" + link, reader)

    def test_standalone_rejects_linked_source(self):
        import install as installer
        source = self.base / "spydell-plan"
        source.symlink_to(ROOT / "skills/spydell-plan", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symbolic link"):
            installer.portable_skill(source, self.base / "stage")

    def test_standalone_instruction_matches_matrix(self):
        import hashlib
        import json
        from spydell import assignments, handoff

        self.invoke()
        assignment = assignments.prepare("plan", ["system"], "", [], False)
        files = list(assignment["sources"])
        view = dict(assignment=assignment, user_goal="plan", mode="full", complete=True, version="v1")
        packet = self.base.resolve() / "files.json"
        packet.write_text(json.dumps(dict(files=files)))
        result = handoff.prepare(view, self.skills.resolve(), packet)
        receipt = result["delivery"]
        prompt = json.loads(result["prompt"].split("\n")[1])
        self.assertEqual(prompt["assignment"]["sources"], receipt["required"])
        name = "spydell-plan/SKILL.md"
        path = self.skills / name
        self.assertEqual(receipt["required"][name], hashlib.sha256(path.read_bytes()).hexdigest())
        path.write_text(path.read_text() + "additional instruction")
        with self.assertRaisesRegex(ValueError, "матрицей"):
            handoff.prepare(view, self.skills.resolve(), packet)

    def test_testing_workflow_install(self):
        existing = self.project / "openspec/changes/old/acceptance/results.json"
        existing.parent.mkdir(parents=True)
        existing.write_text('{"build":"legacy"}')
        for _ in range(2):
            self.invoke("--project", self.project)
            directory = self.project / "openspec/schemas/spydell"
            rules = yaml.safe_load((self.project / "openspec/config.yaml").read_text())["rules"]
            self.assertEqual(sum("test-strategy.md" in s for s in rules["specs"]), 1)
            for name, anchor in (("spec","counterexample"),("design","invariant"),
                                 ("qa-plan","test sync"),("tasks","TDD")):
                self.assertIn(anchor, (directory / f"templates/{name}.md").read_text())
            for name in ("schema.yaml", "templates/qa-plan.md"):
                source = (directory / name).read_text()
                self.assertNotIn("only what a script cannot", source)
                self.assertIn("Preserve links to technical checks",source)
                self.assertRegex(source, "Legacy only: .*kind=qa")
                self.assertIn("In v2 edit YAML and run test sync", source)
            self.assertTrue((self.skills / "spydell/references/test-strategy.md").is_file())
            self.assertTrue((self.skills / "spydell/docs/testing-sync.md").is_file())
            self.assertIn("](../spydell/docs/testing-sync.md)", (self.skills / "spydell-qa/SKILL.md").read_text())
            self.assertFalse((existing.parent / "testing.yaml").exists())
            self.assertEqual(existing.read_text(),'{"build":"legacy"}')

    def test_installed_engineering_handoff(self):
        import json
        from spydell import assignments, handoff

        self.invoke()
        packet = self.base.resolve() / "files.json"
        for action in ("spec", "implement", "verify"):
            with self.subTest(action=action):
                assignment = assignments.prepare(action, ["system"], "", [], False)
                packet.write_text(json.dumps(dict(files=list(assignment["sources"]))))
                view = dict(assignment=assignment, user_goal=action, mode="full", complete=True,
                            cycle={"step": "act"}, version="v1")
                receipt = handoff.prepare(view, self.skills.resolve(), packet)["delivery"]
                self.assertIn("spydell/references/engineering.md", receipt["required"])

    def test_conflict_preflight_and_backed_up_replacement(self):
        target = self.skills / "spydell"
        target.mkdir(parents=True)
        custom = target / "SKILL.md"
        custom.write_text("local custom version", encoding="utf-8")
        self.invoke(success=False)
        self.assertEqual(custom.read_text(), "local custom version")
        self.assertEqual([p.name for p in self.skills.iterdir()], ["spydell"])
        self.invoke("--replace")
        self.assertEqual(custom.read_bytes(), (ROOT / "skills/spydell/SKILL.md").read_bytes())
        copies = list(self.backups.glob("*/skills/spydell/SKILL.md"))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_text(), "local custom version")

    def test_project_merge_preserves_user_data_and_is_repeatable(self):
        config = self.project / "openspec/config.yml"
        config.parent.mkdir()
        original = {"schema": "custom-user-schema", "store": "user-store", "references": ["shared"],
                    "context": "Existing product context", "custom": {"keep": True},
                    "rules": {"proposal": ["User rule"]},
                    "operations": {"apply": {"guidance": ["User guidance"]}}}
        config.write_text(yaml.safe_dump(original), encoding="utf-8")
        existing = self.project / "openspec/changes/existing/proposal.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("existing proposal", encoding="utf-8")
        args = ("--project", self.project, "--project-only")
        self.assertIn("init --inspect", self.invoke(*args).stdout)
        result = yaml.safe_load(config.read_text())
        for key in ["schema", "store", "references", "custom"]:
            self.assertEqual(result[key], original[key])
        self.assertTrue(result["context"].startswith(original["context"]))
        self.assertIn("User rule", result["rules"]["proposal"])
        self.assertIn("User guidance", result["operations"]["apply"]["guidance"])
        self.assertEqual(existing.read_text(), "existing proposal")
        self.assertFalse(self.skills.exists())
        self.assertTrue((self.project / "openspec/schemas/spydell/schema.yaml").is_file())
        self.assertTrue((self.project / "openspec/schemas/spydell-design/schema.yaml").is_file())
        before = config.read_bytes()
        self.invoke(*args)
        self.assertEqual(config.read_bytes(), before)

    def test_upgrade_replaces_superseded_wording_in_order_and_keeps_user_rules(self):
        example = yaml.safe_load((ROOT / "openspec/config.example.yaml").read_text(encoding="utf-8"))
        superseded = yaml.safe_load((ROOT / "openspec/superseded.yaml").read_text(encoding="utf-8"))
        current = example["operations"]["apply"]["guidance"]
        user = "Project rule: Fix every confirmed finding and rerun checks for security fixes."
        example["operations"]["apply"]["guidance"] = [superseded[0], *current[2:], user]
        config = self.project / "openspec/config.yaml"
        config.parent.mkdir()
        config.write_text(yaml.safe_dump(example, width=80), encoding="utf-8")
        result = self.invoke("--project", self.project, "--project-only")
        self.assertIn("Superseded entry removed", result.stdout)
        guidance = yaml.safe_load(config.read_text(encoding="utf-8"))["operations"]["apply"]["guidance"]
        self.assertEqual(guidance, [*current, user])

    def test_upgrade_replaces_old_acceptance_task_rules_without_touching_user_rules(self):
        example = yaml.safe_load((ROOT / 'openspec/config.example.yaml').read_text(encoding='utf-8'))
        superseded = yaml.safe_load((ROOT / 'openspec/superseded.yaml').read_text(encoding='utf-8'))
        old = superseded[:3]
        self.assertEqual(len(old), 3)
        config = self.project / 'openspec/config.yaml'
        config.parent.mkdir()
        config.write_text(yaml.safe_dump({'rules': {'tasks': old + ['User task rule']}}), encoding='utf-8')
        self.invoke('--project', self.project, '--project-only')
        actual = yaml.safe_load(config.read_text(encoding='utf-8'))['rules']['tasks']
        self.assertEqual(actual, ['User task rule', *example['rules']['tasks']])

    def test_upgrade_replaces_superseded_context_and_keeps_user_context(self):
        example = yaml.safe_load((ROOT / "openspec/config.example.yaml").read_text(encoding="utf-8"))
        superseded = yaml.safe_load((ROOT / "openspec/superseded.yaml").read_text(encoding="utf-8"))
        old = superseded[-1]
        config = self.project / "openspec/config.yaml"
        config.parent.mkdir()
        config.write_text(yaml.safe_dump({"context": f"User product context\n\n{old}\n"}, width=80), encoding="utf-8")
        result = self.invoke("--project", self.project, "--project-only")
        self.assertIn("Superseded entry removed from context", result.stdout)
        context = yaml.safe_load(config.read_text(encoding="utf-8"))["context"]
        self.assertEqual(context, f"User product context\n\n{example['context'].strip()}\n")

    def test_user_schema_installs_once_and_project_gets_config_only(self):
        schemas = self.base / "user-schemas"
        args = ("--user-schema", "--schema-dir", schemas, "--project", self.project, "--project-only")
        self.invoke(*args)
        for name in ("spydell", "spydell-design"):
            self.assertEqual((schemas / name / "schema.yaml").read_bytes(),
                             (ROOT / "openspec/schemas" / name / "schema.yaml").read_bytes())
        self.assertFalse((self.project / "openspec/schemas").exists())
        config = yaml.safe_load((self.project / "openspec/config.yaml").read_text())
        self.assertIn("rules", config)
        self.assertFalse(self.skills.exists())
        self.assertIn("no changes", self.invoke(*args).stdout)

    def test_user_schema_link_to_clone_is_left_alone(self):
        schemas = self.base / "user-schemas"
        schemas.mkdir()
        (schemas / "spydell").symlink_to(ROOT / "openspec/schemas/spydell")
        result = self.invoke("--user-schema", "--schema-dir", schemas, "--project-only")
        self.assertIn("linked to this clone", result.stdout)
        self.assertTrue((schemas / "spydell").is_symlink())
        self.assertTrue((schemas / "spydell-design/schema.yaml").is_file())

    def test_invalid_config_does_not_partially_install(self):
        config = self.project / "openspec/config.yaml"
        config.parent.mkdir()
        config.write_text("rules: invalid\n", encoding="utf-8")
        self.invoke("--project", self.project, success=False)
        self.assertFalse(self.skills.exists())
        self.assertFalse((self.project / "openspec/schemas").exists())
        self.assertEqual(config.read_text(), "rules: invalid\n")

    def test_legacy_entry_stops_mixed_install_before_backup(self):
        for name in ("ai-agents", "evaluator", "systems", "triz", "unslop"):
            old = self.skills / f"spydell-{name}"
            old.mkdir(parents=True)
            self.assertIn(str(old), self.invoke("--replace", success=False).stderr)
            self.assertFalse(self.backups.exists())
            self.assertEqual(list(self.skills.iterdir()), [old])
            old.rmdir()

    def test_failure_restores_existing_files(self):
        spec = importlib.util.spec_from_file_location("spydell_test_installer", ROOT / "install.py")
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        target = self.skills / "spydell"
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text("custom content", encoding="utf-8")
        original_copytree = installer.shutil.copytree

        def fail_one_copy(source, destination, *args, **kwargs):
            if Path(source) == ROOT / "skills/spydell-architecture":
                raise OSError("Simulated write failure")
            return original_copytree(source, destination, *args, **kwargs)

        argv = ["install.py", "--skills-dir", str(self.skills), "--backup-dir", str(self.backups), "--replace"]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(installer.shutil, "copytree", fail_one_copy):
            with self.assertRaises(OSError):
                installer.main()
        self.assertEqual((target / "SKILL.md").read_text(), "custom content")
        self.assertFalse((self.skills / "spydell-architecture").exists())



if __name__ == "__main__":
    unittest.main()
