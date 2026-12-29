import copy
import unittest

from spydell.artifacts import compare_matrix


class Provenance(unittest.TestCase):
    def test_decision_is_distinct_from_coverage(self):
        ref = dict(id="R1_Q1", map="docs/.spydell/topic/map.md", level="requirement",
                   resolution="resolved", target="map.md:2")
        row = dict(path="spec", requirement="REQ1", scenario="One", tasks=["1"], checks=["t"],
                   unresolved=[], qa_cases=[], origin_refs=[ref])
        a = dict(operation="matrix", scope="change", planning="/a", change="demo", issues=[],
                 revision="1", complete=True, rows=[row], unlinked_qa_cases=[])
        b = copy.deepcopy(a)
        ref["target"] = "map.md:3"
        self.assertTrue(compare_matrix(a, b)["unchanged"])
        ref["resolution"] = "unresolved"
        delta = compare_matrix(b, a)
        self.assertFalse(delta["unchanged"])
        self.assertFalse(delta["removed"])
        self.assertEqual(delta["origins_removed"][0]["id"], "R1_Q1")


class Knowledge(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = self.root / "openspec/changes/demo"
        self.spec = self.base / "specs/a/spec.md"
        self.spec.parent.mkdir(parents=True)
        self.spec.write_text("### Requirement: REQ1 Foo\nBased on R1_Q1\n#### Scenario: SC-abc New\n- **WHEN** x\n- **THEN** y")
        self.table = self.base / "acceptance/spec-matrix.md"
        self.table.parent.mkdir()
        self.table.write_text("[Map](../../../../docs/.spydell/topic/map.md)\n\n"
                              "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n"
                              "| REQ1 Foo | SC-abc Old | test; Q01 | 1 |\n")
        (self.table.parent/"qa-plan.md").write_text("| ID | Scenario |\n|---|---|\n| Q01 | SC-abc |")
        self.map = self.root / "docs/.spydell/topic/map.md"
        self.map.parent.mkdir(parents=True)
        self.map.write_text("### R1_Q1\nYes.")
        (self.base / "proposal.md").write_text("[a](../../../docs/.spydell/topic/map.md) [b](../../../docs/.spydell/b/map.md)")

    def test_scenario_identity(self):
        from spydell.trace import inspect
        self.assertEqual(inspect(self.base), [])
        self.spec.write_text(self.spec.read_text() + "\n#### Scenario: SC-abc Duplicate")
        self.assertTrue(inspect(self.base))

    def test_map_resolution(self):
        from spydell.index import Index
        index = Index(self.root)
        answer = index.search("REQ1", change="demo")
        self.assertFalse(answer["issues"])
        self.assertEqual(len(answer["hits"]), 2)
        hit = index.search("R1_Q1", paths=["docs/.spydell/topic/map.md"], lookup=True)
        self.assertEqual(len(hit["hits"]), 1)
        self.assertNotIn(str(self.spec.relative_to(self.root)), index._cache)

    def test_git_overlay_and_impact(self):
        import subprocess
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        git("init")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "-m", "baseline")
        from spydell.semantic import compare
        self.assertEqual(compare(self.root, "HEAD")["changes"], [])
        self.map.write_text("### R1_Q1\nNo.")
        report, = compare(self.root, "HEAD")["changes"]
        self.assertEqual(report["impact"]["qa_cases"], ["Q01"])
        self.assertEqual(report["impact"]["implemented_by"], ["1"])
        self.assertEqual(report["decisions"][0]["id"], "R1_Q1")
        self.map.unlink()
        self.assertIn("unresolved", str(compare(self.root, "HEAD")))
        self.spec.with_name("new.md").write_text("### Requirement: REQ2\n#### Scenario: Another")
        self.assertIn("REQ2", str(compare(self.root, "HEAD")))
        with self.assertRaises(ValueError):
            compare(self.root, "--help")

    def test_scoped_matrix_budget_and_portable_comparison(self):
        from spydell.knowledge import compact
        row = dict(path="spec", requirement="REQ1", scenario="SC-abc Hello", scenario_id="SC-abc",
                   tasks=["1"], checks=["t"], unresolved=[], qa_cases=[])
        a = dict(operation="matrix", scope="change", planning="/a", change="demo", issues=[],
                 revision="1", complete=True, rows=[row], unlinked_qa_cases=[],
                 git=dict(roots=["a"*40], path="."))
        b = copy.deepcopy(a)
        b["planning"] = "/b"
        b["rows"][0]["scenario"] = "SC-abc Renamed"
        self.assertTrue(compare_matrix(a, b)["unchanged"])
        b["git"]["path"] = "other"
        with self.assertRaises(ValueError):
            compare_matrix(a, b)
        a["issues"] = ["missing links"]
        compact(a, {}, None, 2)
        self.assertEqual(a["issues"], ["missing links"])
        self.assertTrue(a["over_budget"])
        self.assertEqual(a["impact"]["checked_by"], ["t"])

    def test_typed_links(self):
        from spydell import domain, links
        for kind in domain.RELATIONS:
            ref, = links.occurrences(f'[target](map.md "spydell:{kind}")')
            self.assertEqual(ref.relation, kind)

    def test_document_dependencies_and_rename(self):
        import subprocess
        from spydell.semantic import report
        (self.base / "tasks.md").write_text("- [ ] 1 Retry. Depends on 2\n- [ ] 2 Publish. Depends on none\n")
        subprocess.run(["git", "init"], cwd=self.root, capture_output=True, check=True)
        result = report(self.root, "demo")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["impact"]["depends_on"], {"1": ["2"]})
        self.assertEqual(result["rows"][0]["origin_refs"][0]["resolution"], "resolved")
