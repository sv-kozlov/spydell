"""Initialization with temporary profiles and synthetic provider responses only."""

from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from spydell import agents, mcp_access, review, review_catalog
from spydell.state import Project


class Inventory(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.home / "project"
        self.root.mkdir()
        self.enterContext(patch.dict(os.environ, {"HOME": str(self.home), "PATH": os.environ["PATH"],
                                                  "CODEX_THREAD_ID": "thread-secret"}, clear=True))

    def write(self, name, data):
        file = self.home / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(data if isinstance(data, str) else json.dumps(data))

    def cli(self, *args, expected=0):
        proc = subprocess.run([sys.executable, "-m", "spydell", "--root", self.root, "init", "--json", *args],
                              capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        return json.loads(proc.stdout)["delegation"] if proc.stdout else None

    def test_inventory_permissions_and_no_credentials(self):
        self.write(".codex/config.toml", 'model="configured"\nsandbox_mode="workspace-write"\napproval_policy="on-request"')
        self.write(".codex/models_cache.json", {"models": [{"visibility": "list", "slug": "cached"}]})
        self.write(".pi/agent/settings.json", {"defaultModel": "p1", "defaultProvider": "local"})
        self.write(".pi/agent/models.json", {"providers": {"local": {"apiKey": "secret", "models": [{"id": "p2"}]}}})
        self.write(".config/opencode/opencode.json", {"model": "vendor/org/m1", "permission": {"edit": "ask"}})
        self.write(".local/state/opencode/model.json", {"recent": [{"providerID": "vendor", "modelID": "m2"}]})
        self.write(".claude/settings.json", {"permissions": {"allow": ["Bash(secret)"], "deny": ["secret"]},
                                             "env": {"ANTHROPIC_MODEL": "opus", "ANTHROPIC_API_KEY": "secret"}})
        self.write(".pi/agent/auth.json", {"token": "secret"})
        os.environ.update(OPENROUTER_API_KEY="secret", DEEPSEEK_API_KEY="secret", OPENAI_API_KEY="  ")
        with patch("shutil.which", side_effect=lambda n: n if n in ("opencode", "pi", "codex") else None), \
                patch("subprocess.Popen", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            info = agents.discover(self.root)
        items = {x["agent"]: x for x in info["candidates"]}
        self.assertEqual(info["host"], "codex")
        self.assertEqual(items["codex"]["permissions"]["sandbox_mode"], "workspace-write")
        self.assertEqual(items["codex"]["models"][0]["source"], "cached")
        self.assertTrue(items["pi"]["credentials_file"])
        self.assertEqual(items["claude"]["permissions"], {"allow": 1, "deny": 1})
        self.assertEqual(items["opencode"]["permissions"], {"edit": "ask"})
        self.assertEqual(items["opencode"]["models"][0]["source"], "recent")
        choices = [o["selection"] for o in info["options"]]
        self.assertEqual(choices[0], agents.choice("current"))
        self.assertNotIn("claude", {c["agent"] for c in choices})
        self.assertIn(agents.choice("opencode", "vendor", "org/m1"), choices)
        self.assertIn(agents.choice("pi", "local", "p2"), choices)
        self.assertEqual([x["name"] for x in info["providers"]], ["OpenRouter", "DeepSeek"])
        self.assertIn(agents.choice("api", "openrouter.ai"), choices)
        self.assertNotIn("secret", json.dumps(info) + agents.describe(info))
        self.assertFalse(info["authorized"])
        self.assertEqual(agents.policy(self.root)["external_review"], "ask")

    def test_invalid_profiles_unsafe_names_and_link(self):
        self.write(".codex/config.toml", 'model="sk-secret"')
        self.write(".pi/agent/settings.json", {"defaultModel": "secret", "defaultProvider": "https://secret"})
        self.write(".config/opencode/opencode.json", "{bad")
        (self.home / ".pi/agent/models.json").symlink_to(self.home / ".pi/agent/settings.json")
        os.environ["OPENROUTER_API_KEY"] = "secret"
        info = agents.discover(self.root)
        self.assertNotIn("secret", str(info))
        self.assertTrue(any(x.get("settings_unreadable") for x in info["candidates"]))
        with self.assertRaises(ValueError):
            agents.choice("pi", "test", "secret")

    def test_local_roles_and_retaining_choices(self):
        info = agents.discover(self.root)
        with patch("builtins.input", side_effect=["0", "999", "1", "1"]), redirect_stderr(io.StringIO()):
            agents.configure(self.root, info, {}, True)
        self.assertEqual(agents.policy(self.root), dict(review="current", tasks="current",
                                                        external_review="not_required", authorized=False))
        with patch("spydell.review._execute", side_effect=AssertionError):
            report = review.run({"root": self.root, "request": "-"})
        self.assertEqual(report["reason"], "current_model")
        self.assertFalse(report["external"])
        self.assertFalse(report["attempts"])
        with patch("builtins.input", side_effect=AssertionError), redirect_stderr(io.StringIO()) as out:
            agents.configure(self.root, agents.discover(self.root), {}, True)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(agents.policy(self.home)["review"], "unknown")
        with self.assertRaises(ValueError):
            agents.choice("current", "provider")

    def test_inspect_is_read_only_and_cli_respects_existing_roles(self):
        self.assertEqual(self.cli("--inspect")["mcp"]["mode"], "read_only")
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse((self.home / ".config/spydell").exists())
        self.cli("--inspect", "--review-agent", "off", expected=2)
        self.cli("--check-provider", "openrouter", expected=2)
        self.assertEqual(list(self.root.iterdir()), [])
        info = self.cli("--review-agent", "current", "--tasks-agent", "codex", "-", "model")
        self.assertEqual(info["tasks"]["selected"], agents.choice("codex", None, "model"))
        self.assertEqual(self.cli("--tasks-agent", "off")["review"]["status"], "current")
        p = Project(self.root)
        old = mcp_access.load(p)
        custom = mcp_access.preview(old, "allow", "project.init")
        mcp_access.save(p, old, custom, resolve_project=lambda: p)
        self.assertEqual(self.cli("--inspect")["mcp"]["write"], ["project.init"])

    def test_check_is_explicit_and_never_generates(self):
        self.assertEqual(self.cli("--inspect", "--check-provider", "openrouter", expected=1)["account"]["status"],
                         "missing_key")
        os.environ.update(OPENROUTER_API_KEY="router-secret", OPENCODE_GO_API_KEY="go-secret")
        with patch("spydell.review_catalog._get", side_effect=[{}, [{"id": "org/a"}, {"id": "bad path"}]]) as get:
            result = review_catalog.inspect_account("openrouter")
            self.assertEqual(result["models"], ["org/a"])
            self.assertEqual(result["source"], "account")
            self.assertEqual(get.call_count, 2)
        meters = {p: {"status": "ok", "percent": 5} for p in ("rolling", "weekly", "monthly")}
        with patch("spydell.review_catalog._get", side_effect=[meters, [{"id": "m"}, {"id": "old", "status": "removed"}]]):
            result = review_catalog.inspect_account("opencode-go")
            self.assertEqual(result["models"], ["m"])
            self.assertEqual(result["source"], "public")
        with patch("spydell.review_catalog._get", side_effect=OSError("secret")):
            result = review_catalog.inspect_account("openrouter")
            self.assertEqual(result["status"], "connection")
            self.assertNotIn("secret", str(result))
