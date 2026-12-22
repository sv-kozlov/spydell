"""Codex should see a narrow planning pointer only in OpenSpec projects."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from evals.check_codex_hook import verdict

ROOT = Path(__file__).resolve().parents[1]


class PlanningHook(unittest.TestCase):
    def test_project_rule_also_covers_combined_work_without_the_hint(self):
        rules = (ROOT / "skills/spydell/assets/agents-block.md").read_text()
        line, = [line for line in rules.splitlines() if "`spydell-plan`" in line]
        for phrase in ("планирования с выполнением", "до обзора файлов",
                       "стартовой подсказки нет"):
            self.assertIn(phrase, line)

    def test_enabled_changed_content_needs_user_trust(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            (root / "openspec/changes").mkdir(parents=True)
            hook = dict(pluginId="spydell@spydell", eventName="sessionStart", enabled=True)
            entry = dict(cwd=str(root), errors=[], hooks=[hook])
            for value, expected in (("trusted", "ready"), ("managed", "ready"),
                                    ("modified", "modified"), ("untrusted", "untrusted"),
                                    ("other", "unknown")):
                hook["trustStatus"] = value
                self.assertEqual(verdict({"data": [entry]}, root), expected)
            hook.update(enabled=False, trustStatus="trusted")
            self.assertEqual(verdict({"data": [entry]}, root), "disabled")

    def test_diagnostics_require_this_plugin_event_and_project(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            hook = dict(pluginId="spydell@spydell", eventName="sessionStart",
                        enabled=True, trustStatus="trusted")
            entry = dict(cwd=str(root), errors=[], hooks=[
                dict(hook, pluginId="other"), dict(hook, eventName="userPromptSubmit")
            ])
            response = {"data": [entry]}
            self.assertEqual(verdict(response, root), "missing")
            entry["hooks"].append(hook)
            self.assertEqual(verdict(response, root), "outside")
            self.assertEqual(verdict(response, root.parent), "unknown")
            entry["errors"].append({"message": "invalid config"})
            self.assertEqual(verdict(response, root), "unknown")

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
