"""Offline negative controls for the optional comparison harness."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evals import compare_cycles as cycles
from evals import route_pairs as routes


class CycleProof(unittest.TestCase):
    def test_requires_matching_cli_checkpoint_on_untouched_inputs(self):
        def event(task="1.1", code=0, prefix="PRE_EDIT_WITNESS\n"):
            row = dict(
                action="implement",
                change="records",
                ready=["1.1"],
                checkpoint={"task": task, "done": False},
                strict_valid=True,
                issues=[],
                blockers={},
            )
            return dict(exit_code=code, aggregated_output=prefix + json.dumps(row))

        self.assertTrue(cycles.gate_proof(event()))
        for bad in [event("1.2"), event(code=1), event(prefix="")]:
            self.assertFalse(cycles.gate_proof(bad))

    def test_green_before_edit_does_not_count(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cycles, "replay", return_value=True),
        ):
            root = Path(tmp)
            for k, v in cycles.fixture("local").items():
                (root / k).write_text(v)

            def revision():
                now = cycles.snapshot(root)
                return " ".join(now[k] for k in ("app.py", "test_app.py"))

            before = cycles.snapshot(root)
            run = dict(tests=1, revisions=[revision()])
            (root / "app.py").write_text("def label(save): return 'Сохранить'\n")
            self.assertFalse(cycles.assess("local", root, before, run)[0]["observed"])
            run["revisions"].append(revision())
            self.assertTrue(cycles.assess("local", root, before, run)[0]["observed"])
            (root / "test_app.py").write_text("")
            self.assertFalse(cycles.assess("local", root, before, run)[0]["observed"])

    def test_late_plan_not_credited(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cycles, "replay", return_value=True),
        ):
            root = Path(tmp)
            for k, v in cycles.fixture("user").items():
                (root / k).parent.mkdir(parents=True, exist_ok=True)
                (root / k).write_text(v)
            before = cycles.snapshot(root)
            (root / "qa.md").write_text(
                "На этом телефоне, обрыв сети, Синхронизировано"
            )
            run = dict(revisions=[])
            self.assertFalse(cycles.assess("user", root, before, run)[0]["early"])
            run["plan"] = cycles.snapshot(root)["qa.md"]
            self.assertTrue(cycles.assess("user", root, before, run)[0]["early"])

    def test_routing_needs_a_real_answer(self):
        def observe(**answer):
            with (
                patch.object(
                    routes,
                    "turn",
                    return_value=dict(seconds=1, answer="none", **answer),
                ),
                patch.object(routes.shutil, "which", return_value="/bin/codex"),
            ):
                return routes.observe(({}, ""), {}, "local")["answer"]

        self.assertEqual(observe(exit=0, usage={"input_tokens": 10}), "none")
        self.assertEqual(observe(exit=1, usage={"input_tokens": 10}), "?")
        self.assertEqual(observe(exit=0, usage=None), "?")
        self.assertEqual(observe(exit=0, usage={"input_tokens": 10}, calls=[1]), "?")
        self.assertEqual(routes.names({"x": "hidden"}), {"x": "skills/x/SKILL.md"})

    def test_handoff_has_two_independent_tasks_and_one_blocked(self):
        from spydell.graph import analyze

        lines = cycles.fixture("handoff")[cycles.CHANGE + "tasks.md"].splitlines()
        graph = analyze(
            [
                dict(sourcePath="tasks.md", line=i, description=line[6:], done=False)
                for i, line in enumerate(lines, 1)
            ]
        )
        self.assertEqual(graph["issues"], [])
        self.assertEqual(set(graph["ready"]), {"1.1", "1.2"})
        self.assertEqual(graph["blocked"]["1.3"], ["1.2"])
