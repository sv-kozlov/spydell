"""Rehearse activation and rollback without rewriting old acceptance."""

import json
import shutil
import subprocess
from tests.test_testing import TestingProject


class Migration(TestingProject):
    def setUp(self):
        super().setUp()
        (self.accept / "testing.yaml").rename(self.root / "draft.yaml")
        self.cases = self.accept / "qa-plan.md"
        self.cases.write_text("## Cases\n\n" + self.cases.read_text())
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        changed = self.root / "web/editor/new"
        changed.parent.mkdir(parents=True)
        changed.touch()

    def test_existing_reports_untouched(self):
        for name, value in [
            ("acceptance.md", "Результат [см. план](acceptance/qa-plan.md)"),
            (
                "acceptance/results.json",
                '{"revision":"legacy","build":"previous","checks":[]}',
            ),
        ]:
            path = self.package / name
            path.write_text(value)
            before = {p: p.read_bytes() for p in self.package.rglob("*") if p.is_file()}
            migration = self.query("inventory")["migration"]
            self.assertEqual(migration["mode"], "separate_change")
            self.assertEqual(migration["rules"], ["records/retry"])
            self.assertIn(self.change, migration["reference"])
            outcome = self.cli("sync", "--path", "draft.yaml")
            self.assertIn("legacy_results_present", outcome.stderr)
            self.assertEqual(self.query()["mode"], "legacy")
            self.assertEqual(
                before,
                {p: p.read_bytes() for p in self.package.rglob("*") if p.is_file()},
            )
            path.unlink()

    def test_clean_activation_rollback(self):
        copy = self.root / "prior"
        shutil.copytree(self.package, copy)
        self.assertEqual(self.query("inventory")["migration"]["mode"], "map_cases")
        first = self.query("sync", path="draft.yaml")
        result = self.cli(
            "sync", "--path", "draft.yaml", "--write", "--revision", first["revision"]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.query()["mode"], "v2")
        self.assertEqual(self.query("sync")["changed"], [])
        for name in json.loads(result.stdout)["changed"]:
            dest = self.root / name
            old = copy / dest.relative_to(self.package)
            if old.exists():
                dest.write_bytes(old.read_bytes())
            else:
                dest.unlink()
        self.assertEqual(self.query()["mode"], "legacy")
        self.assertEqual(
            self.cases.read_bytes(), (copy / "acceptance/qa-plan.md").read_bytes()
        )

    def test_empty_report(self):
        (self.accept / "results.json").touch()
        self.assertEqual(
            self.query("inventory")["migration"]["mode"], "separate_change"
        )
        with self.assertRaises(ValueError):
            self.query()
