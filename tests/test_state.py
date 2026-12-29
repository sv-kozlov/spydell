import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.state import Project, StateError


class StateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.plan = self.root / "plan"
        self.path = self.plan / "openspec/changes/item"
        self.path.mkdir(parents=True)
        self.task = self.path / "tasks.md"
        self.task.write_text("- [ ] 1.1 Test\n")
        root = {"root": {"path": str(self.plan), "store_id": "team"}}
        self.answers = {
            "context": root,
            "list": dict(root, changes=[{"name": "item"}]),
            "status": dict(
                root,
                changeName="item",
                changeRoot=str(self.path),
                schemaName="other",
                artifactPaths={"tasks": {"existingOutputPaths": [str(self.task)]}},
                artifacts=[{"id": "tasks", "status": "done"}],
            ),
            "instructions": dict(
                root,
                changeName="item",
                changeDir=str(self.path),
                schemaName="other",
                contextFiles={"tasks": [str(self.task)]},
                taskTrackingConfigured=True,
                state="ready",
                tasks=[
                    {
                        "sourcePath": str(self.task),
                        "line": 1,
                        "description": "1.1 Test",
                        "done": False,
                    }
                ],
                progress={"total": 1, "complete": 0, "remaining": 1},
            ),
            "validate": {"items": [{"id": "item", "type": "change", "valid": True}]},
        }

    def run_read(self, project):
        def answer(args, **kw):
            return type(
                "Response",
                (),
                {"stdout": json.dumps(self.answers.pop(args[1])), "returncode": 0},
            )

        with patch("spydell.state.subprocess.run", side_effect=answer) as run:
            state = project.read("item")
            self.assertFalse(self.answers)
            for c in run.call_args_list:
                self.assertEqual(c.args[0][-2:], ["--store", "team"])
            return state

    def test_explicit_store_other_schema(self):
        state = self.run_read(Project(self.root, self.plan, "team"))
        self.assertEqual(state.schema, "other")
        self.assertFalse((self.root / "openspec").exists())

    def test_unknown_change_identifies_supplied_name(self):
        self.answers["list"]["changes"] = [{"name": "other"}]
        with self.assertRaisesRegex(StateError, r"change=item.*task.*case"):
            self.run_read(Project(self.root, self.plan, "team"))

    def test_wrong_root(self):
        with self.assertRaises(StateError):
            self.run_read(Project(self.root))

    def test_unrelated_task_file(self):
        self.answers["instructions"]["tasks"][0]["sourcePath"] = str(self.root / "tasks.md")
        with self.assertRaises(StateError):
            self.run_read(Project(self.root, self.plan, "team"))

    def test_escaped_link(self):
        (self.path / "link").symlink_to(self.root)
        with self.assertRaises(StateError):
            self.run_read(Project(self.root, self.plan, "team"))

    def test_missing_cli(self):
        with (
            patch("spydell.state.subprocess.run", side_effect=FileNotFoundError),
            self.assertRaises(StateError),
        ):
            Project(self.plan).read("item")

    def test_wrapped_task_and_changed_continuation(self):
        self.task.write_text("- [ ] 1.1 Test\\\n  second\n#2227\n  - note\n")
        self.answers["instructions"]["tasks"][0]["description"] = "1.1 Test second #2227"
        self.run_read(Project(self.root, self.plan, "team"))

    def test_wrapped_checkpoint(self):
        from spydell.execution import checkpoint

        self.task.write_text("- [ ] 1.1 Test\n  second\n")
        self.answers["instructions"]["tasks"][0]["description"] = "1.1 Test second"
        state = self.run_read(Project(self.root, self.plan, "team"))
        self.assertEqual(checkpoint(state, "1.1")["description"], "1.1 Test second")
        self.task.write_text("- [ ] 1.1 Test\n  changed\n")
        with self.assertRaisesRegex(StateError, "tasks.md:1"):
            checkpoint(state, "1.1")

    def test_changed_continuation(self):
        self.task.write_text("- [ ] 1.1 Test\n  changed\n")
        self.answers["instructions"]["tasks"][0]["description"] = "1.1 Test second"
        with self.assertRaisesRegex(StateError, "tasks.md:1"):
            self.run_read(Project(self.root, self.plan, "team"))
