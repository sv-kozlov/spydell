"""Public measurement over a small catalog through both real transports."""

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP SDK required")
class TestingScale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(
            [sys.executable, "-B", "evals/testing-scale/measure.py", "3"],
            cwd=Path(__file__).resolve().parents[1],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise AssertionError(result.stderr)
        cls.results = json.loads(result.stdout)
        cls.sample = cls.results["samples"][0]

    def test_offline_parity(self):
        sample = self.sample
        self.assertEqual(sample["cases"], 3)
        self.assertEqual(sample["selected"], ["Q01", "test_retry_e2e"])
        self.assertTrue(sample["assignment_bytes"] > 0)
        for channel in ("cli", "mcp"):
            stats = sample[channel]
            self.assertGreater(stats["peak_rss_bytes"], 0)
            for name in ("cold_plan", "repeat_plan", "render"):
                self.assertGreater(stats["ms"][name], 0)
                self.assertEqual(stats["providers"][name], 0)
                self.assertEqual(stats["attachments"][name], 0)

    def test_configured_run(self):
        sample = self.sample
        self.assertEqual(
            sample["counts"], {"passed": 2, "failed": 0, "blocked": 0, "missing": 0}
        )
        for name in ("inventory", "import", "run", "status", "report"):
            self.assertGreater(sample["cli"]["ms"][name], 0)
            self.assertEqual(sample["cli"]["providers"][name], 0)
            self.assertEqual(sample["cli"]["attachments"][name], 0)
        self.assertGreater(sample["cli"]["ms"]["reserve"], 0)
        self.assertGreater(sample["cli"]["ms"]["adapter"], 0)

    def test_suite_dedup(self):
        for channel in ("cli", "mcp"):
            self.assertGreater(self.sample[channel]["ms"]["plan_change"], 0)
        self.assertEqual(self.sample["methods"], ["direct_ui", "e2e"])
        self.assertEqual(self.sample["suites"], ["quick", "regression", "release"])
        self.assertEqual(len(self.results["spydell_sha256"]), 64)

    def test_control(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "control"
            result = subprocess.run(
                [sys.executable, "-B", "evals/testing-scale/probe.py", "--control"],
                cwd=Path(__file__).resolve().parents[1],
                check=False,
                capture_output=True,
                text=True,
                env=dict(os.environ, SCALE_LOG=str(log)),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                log.read_text().splitlines()[:3],
                ["attachment", "provider", "foreign_run"],
            )

    def test_report_parity(self):
        for name in ("status", "report", "render"):
            size = self.sample["cli"]["response_bytes"][name]
            self.assertGreater(size, 0)
            self.assertEqual(self.sample["mcp"]["response_bytes"][name], size)

    def test_skip_foreign_run(self):
        for channel in ("cli", "mcp"):
            reads = self.sample[channel]["foreign_runs"]
            self.assertNotIn("import", reads)
            self.assertEqual(reads["status"], 0)
            self.assertEqual(reads["report"], 0)
        self.assertEqual(self.sample["cli"]["foreign_runs"]["run"], 0)
