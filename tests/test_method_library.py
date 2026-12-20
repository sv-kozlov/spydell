"""Check the self-contained method library without an installed role catalog."""

from pathlib import Path
import os
import re
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "skills/spydell/references"
INDEX = REFS / "methods/index.md"
SPECIAL = REFS / "specialized"


class MethodLibraryTests(unittest.TestCase):
    def test_index_reaches_each_method_once(self):
        index = INDEX.read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)]+)\)", index)
        methods = [p for p in INDEX.parent.glob("*.md") if p != INDEX]
        anchors = [
            f"{page.name}#{heading.lower().replace(' ', '-')}"
            for page in methods
            for heading in re.findall(r"^## (.+)$", page.read_text(encoding="utf-8"), re.M)
        ]
        self.assertEqual(len(set(anchors)), 30)
        self.assertCountEqual([link for link in links if "#" in link], anchors)
        guides = sorted(SPECIAL.glob("*.md"))
        self.assertEqual(len(guides), 13)
        self.assertCountEqual([link for link in links if link.startswith("../specialized/")],
                              [f"../specialized/{page.name}" for page in guides])
        for page in guides:
            self.assertIn(f"(examples/{page.name})", page.read_text(encoding="utf-8"))

    def test_methods_do_not_call_role_catalog(self):
        for folder in (INDEX.parent, SPECIAL):
            for page in folder.rglob("*.md"):
                with self.subTest(page=page.name):
                    self.assertNotRegex(page.read_text(encoding="utf-8"),
                                        r"startup-team:|roles\.py|startup-team-artifacts\.json")

    def test_prd_tools(self):
        result = subprocess.run(
            [sys.executable, "-B", str(SPECIAL / "prd/tests/test_prd_scripts.py")],
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
