"""Public behavior of read-only batch checks."""

import shutil
import unittest

from spydell.matrix_batch import run


def snapshot(change, *, task="1", issues=()):
    row = dict(path="specs/cart/spec.md", requirement="Order", scenario="Retry",
               tasks=[task], checks=["retry"], qa_cases=[], unresolved=[])
    return dict(operation="matrix", change=change, scope="change", planning="/archive",
                revision="r1", rows=[row], issues=list(issues), unlinked_qa_cases=[],
                complete=not issues, authorized=False)


class Compare(unittest.TestCase):
    def test_links_and_completeness_are_separate(self):
        before = snapshot("order")
        pairs = [dict(before=before, after=after) for after in (
            snapshot("order", task="2", issues=["gap"]),
            snapshot("order", issues=["gap"]), before,
        )]
        result = run(None, {"pairs": pairs})
        self.assertFalse(result["complete"])
        self.assertEqual([item["status"] for item in result["results"]],
                         ["links_changed", "incomplete", "unchanged"])
        changed, incomplete, identical = result["results"]
        self.assertTrue(changed["links_changed"])
        self.assertFalse(changed["after_complete"])
        self.assertFalse(incomplete["links_changed"])
        self.assertTrue(identical["complete"])
        self.assertEqual(result["summary"]["removed"], 1)
        self.assertEqual(result["summary"]["added"], 1)
        self.assertNotIn("added", changed)
        self.assertEqual(changed["added_count"], 1)
        self.assertEqual(incomplete["issues_count"], 1)
        details = run(None, {"pairs": pairs, "details": True})
        self.assertEqual(details["summary"], result["summary"])
        self.assertEqual(details["results"][0]["added"][0]["tasks"], ["2"])

    def test_bad_pair_does_not_hide_valid_results_or_allow_success(self):
        old = snapshot("order")
        pairs = [dict(before=old, after=after) for after in (
            "file:///etc/passwd", dict(old, scope="task"), dict(old, issues=[42]),
            dict(old, planning="/other"), dict(old, change="other"), old,
        )]
        result = run(None, {"pairs": [None, *pairs]})
        self.assertFalse(result["complete"])
        self.assertEqual(result["summary"]["errors"], 6)
        self.assertTrue(result["results"][-1]["complete"])
        for item in result["results"][:-1]:
            self.assertTrue(item["issues"])

    def test_empty_matrix_cannot_pass_even_when_marked_complete(self):
        empty = dict(snapshot("order"), rows=[])
        item = run(None, {"pairs": [dict(before=empty, after=empty)]})["results"][0]
        self.assertEqual(item["status"], "incomplete")
        self.assertTrue(item["issues"])

    def test_limits_and_selection_validation_before_project_access(self):
        huge = snapshot("order")
        huge["rows"] *= 10001
        for request in (
            {}, {"changes": []}, {"pairs": []}, {"pairs": [{}] * 129},
            {"pairs": [dict(before=huge, after=huge)]},
            {"changes": ["a", "a"]}, {"changes": ["../x"]}, {"changes": ["archive"]},
            {"pairs": [{}], "details": 1}, {"changes": ["a"], "export": 1}, {"changes": ["a"], "pairs": [{}]},
            {"changes": ["a"], "baseline": [snapshot("b")]},
            {"changes": ["a"], "baseline": [snapshot("a")] * 2},
        ):
            with self.subTest(keys=list(request)), self.assertRaises(ValueError):
                run(None, request)


if __package__:
    from .test_execution import Sandbox, write
else:
    from test_execution import Sandbox, write


@unittest.skipUnless(shutil.which("openspec"), "OpenSpec CLI")
class Active(Sandbox):
    def setUp(self):
        super().setUp()
        self.matrix = self.change / "acceptance/spec-matrix.md"
        write(self.matrix, "| Requirement | Scenario | Test | Tasks |\n|---|---|---|---|\n"
                           "| Retry | Duplicate | retry | 1.1 |\n")

    def test_check_export_compare_and_missing_change(self):
        original = self.snapshot()
        args = {"changes": ["records"]}
        first = run(self.project, dict(args, export=True))
        self.assertTrue(first["complete"], first)
        self.assertEqual(self.snapshot(), original)
        write(self.matrix, self.matrix.read_text().replace("1.1", "1.2"))
        result = run(self.project, dict(args, baseline=first["snapshots"], details=True))
        self.assertNotIn("snapshots", result)
        self.assertFalse(result["complete"])
        self.assertEqual(result["summary"]["links_changed"], 1)
        self.assertEqual(result["results"][0]["added"][0]["tasks"], ["1.2"])
        result = run(self.project, {"changes": ["missing", "records"]})
        self.assertFalse(result["complete"])
        self.assertEqual(result["summary"]["errors"], 1)
        self.assertTrue(result["results"][1]["complete"])

    def test_six_overlaps_in_five_changes_then_none(self):
        names = ["records", "edit", "rename", "drop", "other"]
        for name in names[1:]:
            shutil.copytree(self.change, self.change.with_name(name))

        def spec(name):
            return self.change.with_name(name) / "specs/records/spec.md"

        def remove(*titles):
            return "\n## REMOVED Requirements\n" + "".join(
                f"### Requirement: {title}\n**Reason**: merged\n" for title in titles
            )

        original = self.spec.read_text()
        write(self.spec, original + remove("A", "B", "C", "D", "E"))
        write(spec("edit"), original.replace("ADDED", "MODIFIED") + remove("E"))
        write(spec("rename"), "\n## RENAMED Requirements\n"
              "- FROM: `### Requirement: A`\n- TO: `### Requirement: B`\n")
        write(spec("drop"), remove("C", "D"))
        write(spec("other").parents[1] / "other/spec.md", original)
        spec("other").unlink()
        write(self.change.with_name("edit") / "tasks.md", "Requires archive: records\n" + self.tasks.read_text())
        result = run(self.project, {"changes": names})
        self.assertFalse(result["complete"])
        self.assertEqual(result["dependencies"]["edit"], ["records"])
        self.assertEqual([o["requirement"] for o in result["overlaps"]], [*"ABCDE", "Retry"])
        first = result["overlaps"][0]
        self.assertEqual(first["capability"], "records")
        self.assertEqual([s["operation"] for s in first["sources"]], ["removed", "renamed_from"])
        self.assertEqual(first["sources"][1]["source"], "specs/records/spec.md:3")
        self.assertEqual(result["results"][2]["status"], "incomplete")
        write(self.spec, original.replace("Retry", "Distinct"))
        self.assertEqual(run(self.project, {"changes": names})["overlaps"], [])

    def test_overlap_alone_prevents_success_and_reports_explicit_dependencies(self):
        edit = self.change.with_name("edit")
        shutil.copytree(self.change, edit)
        write(edit / "tasks.md", self.tasks.read_text().replace("Retry.", "Retry. (blocked-by: foundation:1.1)"))
        write(self.root / "openspec/priorities.md",
              "Project goal: Keep records.\n\n"
              "| Initiative | Epic | Priority | Requires MVP |\n|---|---|---|---|\n"
              "| A | edit/update | 1.1 | records/open |\n| A | records/open | 1.2 | — |\n")
        result = run(self.project, {"changes": ["edit", "records"]})
        self.assertEqual(result["summary"]["checked"], 2, result)
        self.assertEqual(result["dependencies"]["edit"], ["foundation", "records"])
        self.assertFalse(result["complete"])
        self.assertEqual(len(result["overlaps"]), 1)
        path = edit / "specs/records/spec.md"
        write(edit / "specs/other/spec.md", path.read_text())
        path.unlink()
        self.assertTrue(run(self.project, {"changes": ["edit", "records"]})["complete"])
