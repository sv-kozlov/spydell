"""Cross-project smoke test. No external tools, credentials or application required."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/spydell-architecture"


class ArchitectureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "example.arch"
        shutil.copyfile(SKILL / "assets/model.arch", self.model)

    def invoke(self, *args, ok=True):
        result = subprocess.run(
            [
                sys.executable,
                str(SKILL / "scripts/generate.py"),
                "--model",
                str(self.model),
                *args,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout

    def test_owner(self):
        info = json.loads(self.invoke("--context", "backend/src/domain.py"))
        self.assertEqual(info["used_by"], ["backend/Entry"])
        self.assertIn("domain-no-db", info["rules"])
        self.invoke("--context", "elsewhere.py", ok=False)
        self.assertFalse((self.root / "generated").exists())

    def test_sources_and_drift(self):
        self.invoke()
        self.invoke("--check")
        root = self.root / "generated"
        self.assertTrue((root / "architecture/arch/system.arch").is_file())
        policy = json.loads((root / "easement/backend/easement.yml").read_text())
        self.assertEqual(policy["rules"]["entry"]["may_depend_on"], ["domain"])
        diagram = root / "likec4/orders.c4"
        self.assertIn(
            "orders.backend.Entry -> orders.backend.Domain", diagram.read_text()
        )
        diagram.write_text("changed")
        self.invoke("--check", ok=False)
        self.assertEqual(diagram.read_text(), "changed")

    def test_conflict(self):
        self.model.write_text(
            self.model.read_text().replace(
                "CHECK: domain", "CHECK: domain\n    DEP: backend/Entry"
            )
        )
        self.invoke(ok=False)
        self.assertFalse((self.root / "generated").exists())

    def test_no_symlink_writes(self):
        (self.root / "generated").symlink_to(self.root, target_is_directory=True)
        self.invoke(ok=False)
        self.assertFalse((self.root / "coverage.json").exists())
