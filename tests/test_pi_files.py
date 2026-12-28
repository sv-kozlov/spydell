import json
import tempfile
import unittest
from pathlib import Path

from spydell.pi_files import inventory, load


class PiFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "example.py"
        self.text = "before\n\ndef run():\n    a = 1\n    return a\nafter\n"
        self.source.write_text(self.text)

    def test_exact_ranges_and_no_other_content(self):
        (self.root / "src").mkdir()
        (self.root / "src/all.py").write_text("one\ntwo\n")
        data = dict(files=["example.py", "src/all.py"], request="Fix\none\ntwo\n\ndef run():\n    a = 1\n    return a")
        files, text = inventory(self.root, data, {})
        self.assertEqual(text, data["request"])
        self.assertEqual(files["available"], {".": ["example.py"], "src": ["all.py"]})
        self.assertEqual(files["provided"], {"example.py": [[3, 5]], "src/all.py": "full"})
        self.assertNotIn("before", str(files))

    def test_never_assume_coverage_by_name_or_stale_excerpt(self):
        for request in ("example.py", "def run():", self.text.replace("a = 1", "a = 2")):
            files, _ = inventory(self.root, dict(files=["example.py"], request=request), {})
            self.assertEqual(files["provided"], {})
        self.source.write_text(self.text * 2)
        self.assertEqual(inventory(self.root, dict(files=["example.py"], request=self.text), {})[0]["provided"], {})

    def test_separate_ranges_and_crlf(self):
        self.source.write_text("a\nb\nc\nd\ne\nf\ng\n")
        files, _ = inventory(self.root, dict(files=["example.py"], request="a\r\nb\r\nc\n-\ne\nf\ng"), {})
        self.assertEqual(files["provided"], {"example.py": [[1, 3], [5, 7]]})

    def test_inline_skill_requires_same_content(self):
        path = self.root / "skills/name/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text("abc")
        data = dict(files=["skills/name/SKILL.md"])
        for value, expected in (("abc", {"skills/name/SKILL.md": "full"}), ("xyz", {})):
            result, _ = inventory(self.root, data, {"instructions": {"name/SKILL.md": value}})
            self.assertEqual(result["provided"], expected)

    def test_reject_unsafe_paths_and_forged_coverage(self):
        (self.root / "link").symlink_to(self.source)
        (self.root / "binary").write_bytes(b"x\0y")
        for names in (["link"], ["../example.py"], [str(self.source)], ["binary"], ["."],
                      [".hidden"], ["missing"], ["example.py"] * 2, ["a\nb"], [None], "example.py"):
            with self.subTest(names=names), self.assertRaises((ValueError, OSError)):
                inventory(self.root, dict(files=names), {})
        for data in (dict(files=[], provided={}), dict(files=[], request="x"*65537), None):
            with self.assertRaises(ValueError):
                inventory(self.root, data, {})

    def test_manifest(self):
        file = self.root / "input.json"
        file.write_text('{"files":[],"files":[]}')
        with self.assertRaises(ValueError):
            load(self.root, file, {})
        file.write_text(json.dumps(dict(files=["example.py"], request=self.text)))
        self.assertEqual(load(self.root, file, {})[0]["provided"], {"example.py": "full"})
