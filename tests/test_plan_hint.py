"""Codex should see a narrow planning pointer only in OpenSpec projects."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PlanningHook(unittest.TestCase):
    def test_registered_command_works_from_a_subdirectory(self):
        manifest = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
        config = json.loads((ROOT / manifest["hooks"]).read_text())
        (handler,) = config["hooks"]["SessionStart"]
        (hook,) = handler["hooks"]
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            inner = root / "src"
            inner.mkdir()

            def invoke():
                return subprocess.run(
                    ["/bin/sh", "-c", hook["command"]],
                    cwd=inner,
                    env={"PATH": os.environ["PATH"], "CLAUDE_PLUGIN_ROOT": str(ROOT)},
                    input="ignored",
                    capture_output=True,
                    check=True,
                    text=True,
                    timeout=hook["timeout"],
                ).stdout

            self.assertEqual(invoke(), "")
            (root / "openspec/changes").mkdir(parents=True)
            result = json.loads(invoke())["hookSpecificOutput"]
            self.assertEqual(result["hookEventName"], "SessionStart")
            self.assertIn("spydell:spydell-plan", result["additionalContext"])
            self.assertNotIn("ignored", result["additionalContext"])
            self.assertFalse(list(inner.iterdir()))
