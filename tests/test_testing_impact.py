"""Read-only inventory on an actual Git index and working tree."""

import subprocess

from spydell.testing.impact import inventory
from spydell.testing.store import load
from tests.test_testing import TestingProject


class Inventory(TestingProject):
    def setUp(self):
        super().setUp()
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=QA",
                "-c",
                "user.email=qa@example.org",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=self.root,
            text=True,
        ).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "snapshot")
        return self.git("rev-parse", "HEAD")

    def inventory(self, **args):
        project = self.reader.project
        return inventory(project, load(project, self.change), args)

    def test_untracked_coordination_lock_is_not_a_product_change(self):
        from spydell.storage import project_lock

        self.commit()
        before = self.inventory()
        with project_lock(self.root) as folder:
            self.assertEqual(self.inventory(), before)
            (folder / "other.md").touch()
        self.assertIn("docs/.spydell/other.md", str(self.inventory()["gaps"]))

    def test_git_layers(self):
        folder = self.root / "server/store"
        folder.mkdir(parents=True)
        for name in ("committed", "staged", "cancelled", "unstaged", "old", "gone"):
            (folder / name).write_text(name)
        (self.root / ".gitignore").write_text("*.tmp\n")
        base = self.commit()
        (folder / "committed").write_text("updated")
        head = self.commit()
        for name in ("staged", "cancelled"):
            (folder / name).write_text("updated")
        self.git("mv", "server/store/old", "server/store/new")
        self.git("add", ".")
        (folder / "cancelled").write_text("cancelled")
        (folder / "unstaged").write_text("updated")
        (folder / "gone").unlink()
        (folder / "новый файл\n2").touch()
        (folder / "ignored.tmp").touch()
        index = self.root / ".git/index"
        before = index.read_bytes(), index.stat().st_mtime_ns
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result["base"], head)
        expected = [
            "server/store/" + name
            for name in (
                "cancelled",
                "gone",
                "new",
                "old",
                "staged",
                "unstaged",
                "новый файл\n2",
            )
        ]
        self.assertEqual(result["paths"], expected)
        self.assertEqual(result["gaps"], [])
        explicit = self.inventory(base="HEAD~1")
        self.assertEqual(explicit["base"], base)
        self.assertEqual(
            explicit["paths"], sorted([*expected, "server/store/committed"])
        )
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns), before)
        for ref in ("--help", "missing", ""):
            with self.subTest(ref=ref), self.assertRaisesRegex(ValueError, "base"):
                self.inventory(base=ref)

    def legacy(self):
        self.save()
        (self.accept / "testing.yaml").unlink()
        self.commit()

    def test_impact_shared(self):
        components = self.catalog["components"]
        components["store"].update(
            paths=["server/**/value*.py"], depends_on=["records"]
        )
        components["via"] = {
            "paths": ["via/**"],
            "depends_on": ["store"],
            "consumers": "complete",
        }
        components["records"]["depends_on"] = ["via", "store"]
        components["import"] = {
            "paths": ["import/**"],
            "depends_on": ["via"],
            "consumers": "complete",
        }
        components["other"] = {"paths": ["server/*.py"]}
        rules = self.catalog["rules"]
        rules["records/retry"]["checks"].append("Q01")
        for key in ("import", "other"):
            rules[key + "/read"] = {
                "components": [key],
                "surfaces": ["internal"],
                "reason": "read",
                "risk": "ordinary",
                "checks": ["test_" + key],
            }
        self.legacy()
        path = "server/a/b/value1.py"
        (self.root / path).parent.mkdir(parents=True)
        (self.root / path).touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(
            result.get("affected"),
            {
                "records/retry": [path, "store", "records"],
                "import/read": [path, "store", "via", "import"],
            },
        )
        self.assertEqual(result["checks"]["import/read"], ["test_import"])
        self.assertEqual(result["components"]["via"], [path, "store", "via"])
        self.assertEqual(result["gaps"], [])
        (self.root / "server/value.py").touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result["affected"]["other/read"], ["server/value.py", "other"])
        self.assertIn({"code": "unknown", "component": "other"}, result["gaps"])

    def test_impact_gap(self):
        self.catalog["components"]["records"]["consumers"] = "partial"
        self.save()
        self.commit()
        path = self.root / "server/store/change"
        path.parent.mkdir(parents=True)
        path.touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(
            result.get("affected"),
            {"records/retry": ["server/store/change", "store", "records"]},
        )
        self.assertEqual(result["checks"]["records/retry"], ["Q01", "test_retry_e2e"])
        self.assertIn({"code": "partial", "component": "records"}, result["gaps"])
        self.assertIn({"code": "missing_fallback"}, result["gaps"])
        self.assertIsNone(result["fallback"])
        self.catalog["fallback"] = "regression"
        self.save()
        (self.root / "unknown.md").touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result["fallback"], "regression")
        self.assertIn({"code": "unmapped", "path": "unknown.md"}, result["gaps"])
        self.assertNotIn({"code": "missing_fallback"}, result["gaps"])

    def test_incremental_inventory(self):
        components = self.catalog["components"] = {}
        rules = self.catalog["rules"] = {}
        self.catalog["suites"] = {}
        for i in range(100):
            key = f"item{i}"
            components[key] = {"paths": [f"src/{key}"], "consumers": "complete"}
            rules[key + "/edit"] = {
                "components": [key],
                "surfaces": ["user_path"],
                "reason": "edit",
                "risk": "ordinary",
            }
        rules["item3/edit"]["checks"] = ["test_retry_e2e", "Q01"]
        rules["item7/edit"]["cards"] = ["not.yet"]
        self.legacy()
        (self.root / "src").mkdir()
        for name in ("item3", "item7"):
            (self.root / "src" / name).touch()

        def snapshot():
            return {
                p: (p.stat().st_mtime_ns, p.read_bytes())
                for p in self.root.rglob("*")
                if p.is_file()
            }

        before = snapshot()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result.get("required_cards"), ["item3/edit", "item7/edit"])
        self.assertEqual(set(result["debt"]), set(rules) - {"item3/edit", "item7/edit"})
        self.assertEqual(result["gaps"], [])
        self.assertEqual(result["mode"], "legacy")
        self.assertEqual(snapshot(), before)

    def test_legacy_matrix_gap_without_catalog(self):
        (self.accept / "testing.yaml").unlink()
        (self.qa / "testing.yaml").unlink()
        self.commit()
        (self.root / "first").touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result.get("matrix_checks"), ["Q01", "test_retry_e2e"])
        self.assertIn(
            {"code": "missing_catalog", "path": "qa/testing.yaml"}, result["gaps"]
        )
        self.assertIn({"code": "unmapped_check", "check": "Q01"}, result["gaps"])
        self.assertEqual(result["affected"], {})

    def test_legacy_unresolved_dependency(self):
        self.catalog["components"]["records"]["depends_on"] = ["missing"]
        self.catalog["fallback"] = "regression"
        self.legacy()
        folder = self.root / "web/editor"
        folder.mkdir(parents=True)
        (folder / "main.js").touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result.get("fallback"), "regression")
        self.assertIn("records/retry", result["affected"])
        self.assertIn(
            {"code": "unknown_component", "component": "missing"}, result["gaps"]
        )
        self.assertIn({"code": "unmapped_check", "check": "Q01"}, result["gaps"])
        self.assertEqual(result["required_cards"], [])

    def test_inventory_does_not_weaken_plan_validation(self):
        for field in ("cards", "components"):
            with self.subTest(field=field):
                rule = self.catalog["rules"]["records/retry"]
                previous = rule[field]
                rule[field] = [] if field == "cards" else ["missing"]
                self.save()
                with self.assertRaisesRegex(ValueError, field):
                    load(self.reader.project, self.change)
                rule[field] = previous

    def test_isolated_cycle_does_not_report_safe_empty_selection(self):
        for name, consumer in (("x", "y"), ("y", "x")):
            self.catalog["components"][name] = {
                "paths": [name],
                "depends_on": [consumer],
                "consumers": "complete",
            }
        self.catalog["rules"]["records/retry"]["checks"].append("Q01")
        self.catalog["fallback"] = "regression"
        self.legacy()
        (self.root / "x").touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertEqual(result["fallback"], "regression")
        self.assertIn({"code": "unmapped_component", "component": "x"}, result["gaps"])
        self.assertEqual(result["affected"], {})

    def test_unborn_head_and_zero_directory_glob(self):
        self.catalog["components"]["store"]["paths"] = ["src/**/file?.py"]
        self.save()
        self.git("add", ".")
        (self.root / "src").mkdir()
        (self.root / "src/file?.py").touch()
        (self.root / "src/fileA.py").touch()
        result = self.inventory()
        self.assertEqual(self.query("inventory"), result)
        self.assertIsNone(result["base"])
        self.assertIn("qa/testing.yaml", result["paths"])
        self.assertEqual(result["components"]["store"], ["src/file?.py", "store"])
        self.assertIn({"code": "unmapped", "path": "src/fileA.py"}, result["gaps"])
