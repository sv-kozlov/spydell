"""Visual interview inputs and local image boundaries."""
import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell import interview, mcp_access
from spydell.mcp_adapter import resolve
from spydell.state import Project

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="


class Media(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, HOME=str(base)))
        self.root = base / "demo"
        self.root.mkdir()
        self.project = Project(self.root)
        (self.root / "sample.png").write_bytes(base64.b64decode(PNG))

    def show(self, **fields):
        _, _, data = resolve(interview.NAME, dict(title="Выбор", questions=[dict(text="Как лучше?", **fields)]))
        return interview.show(data, self.project)

    def test_shared_visuals_validate_at_every_level(self):
        from jsonschema import Draft202012Validator

        schema = interview.tool().inputSchema
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        for kind, good, bad in (("diagram", {"steps": ["A", "B"]}, {"steps": ["A"]}),
                                ("chart", {"type": "bar", "values": [1]}, {"type": "bar", "values": []}),
                                ("image", {"path": "sample.png", "alt": "A"}, {"path": "sample.png"})):
            for level in range(3):
                with self.subTest(kind=kind, level=level):
                    option = {"label": "A"}
                    question = {"text": "Q", "options": [option, {"label": "B"}]}
                    block = {"title": "T", "questions": [question]}
                    target = (block, question, option)[level]
                    target[kind] = good
                    self.assertTrue(validator.is_valid(block))
                    target[kind] = bad
                    self.assertFalse(validator.is_valid(block))
            self.assertIn(kind, schema["$defs"])

    def test_numeric_fallback_and_labels(self):
        result = self.show(chart=dict(type="line", values=[-1.5, 0, 3], labels=["А", "Б", "В"], unit="м"),
                           options=[dict(label="A", chart=dict(type="bar", values=[0])),
                                    dict(label="B", chart=dict(type="line", values=[2, 2]))])
        self.assertIn("График (м) — А: -1.5, Б: 0, В: 3", result.content[0].text)
        self.assertIn("1: 2, 2: 2", result.content[0].text)
        self.assertIsNone(result.meta)

    def test_chart_errors(self):
        for chart in (dict(type="pie", values=[2]), dict(type="bar", values=[]),
                      dict(type="line", values=[2]), dict(type="bar", values=[2], labels=["A","B"]),
                      dict(type="line", values=[1, float("nan")]), dict(type="bar", values=[False]),
                      dict(type="bar", values=[0]*121), dict(type="line", values=[1, "2"])):
            with self.subTest(chart=chart), self.assertRaises(ValueError):
                self.show(chart=chart)
        with self.assertRaises(ValueError):
            self.show(chart=dict(type="bar", values=[1]), diagram=dict(steps=["A", "B"]))

    def test_images_are_deduplicated_and_only_in_app_metadata(self):
        image = dict(path="sample.png", alt="Обложка")
        result = self.show(image=image, options=[dict(label="A", image=image), dict(label="B")])
        self.assertEqual(result.meta["spydell/images"], {"sample.png": "data:image/png;base64,"+PNG})
        self.assertIn("Обложка", result.content[0].text)
        for data in (result.content, result.structuredContent, interview.view()):
            self.assertNotIn(PNG, str(data))

    def test_image_paths_formats_and_size(self):
        (self.root / "bad.jpg").write_bytes(b"not a photo")
        (self.root / "big.png").write_bytes(bytes(4194305))
        (self.root / "alias.png").symlink_to(self.root / "sample.png")
        (self.root / "link").symlink_to(self.root)
        for path in ("../sample.png", str(self.root / "sample.png"), "https://example.org/a.png",
                     "alias.png", "link/sample.png", "bad.jpg", "big.png", "notes.svg", ".git/test.png"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.show(image=dict(path=path, alt="Фото"))

    def test_no_read_through_restricted_or_changed_policy(self):
        policy = mcp_access.load(self.project)
        denied = mcp_access.preview(policy, "deny", "test.report")
        for policies in ([denied], [policy, mcp_access.Policy("changed")]):
            with patch.object(mcp_access, "load", side_effect=policies), self.assertRaises(ValueError):
                self.show(image=dict(path="sample.png", alt="Фото"))
