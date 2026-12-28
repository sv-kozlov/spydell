"""Structural controls for R8/R9. Independent comparison is recorded separately."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from spydell.actions import guide

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
METHODS = SKILLS / "spydell/references/methods"
CASES = json.loads((ROOT / "evals/methods.json").read_text(encoding="utf-8"))


class TransferredMethods(unittest.TestCase):
    def test_only_supported_calls(self):
        from evals.architecture_check import MAIN, SPECIALISTS
        from spydell.doctor import SKILLS as catalog

        names = {
            "spydell",
            "spydell-plan",
            "spydell-spec",
            "spydell-implement",
            "spydell-verify",
            "spydell-grilling",
            "spydell-interviewer",
            "spydell-glossary",
            "spydell-roadmap",
            "spydell-spec-review",
            "spydell-qa",
            "spydell-ui-design",
            "spydell-ui-review",
            "spydell-pencil",
            "spydell-critic",
            "spydell-retro",
            "spydell-architecture",
        }
        self.assertEqual(MAIN | SPECIALISTS, names)
        self.assertEqual(set(catalog), names)
        routing = json.loads((ROOT / "evals/routing.json").read_text(encoding="utf-8"))
        expected = {case["expect"] for case in routing["cases"]}
        self.assertEqual({name for name in expected if name.startswith("spydell")}, names)
        self.assertTrue({"code-review", "ponytail-review"} <= expected & routing["competitors"].keys())
        self.assertEqual(
            {p.parent for p in SKILLS.rglob("SKILL.md")},
            {SKILLS / name for name in names},
        )
        obsolete = {"spydell-" + c["id"] for c in CASES}
        for name in obsolete:
            self.assertFalse((SKILLS / name).exists() or (SKILLS / name).is_symlink())
        for file in [
            ROOT / "evals/routing.json",
            *SKILLS.rglob("*.md"),
            *SKILLS.rglob("*.yaml"),
        ]:
            text = file.read_text(encoding="utf-8")
            self.assertFalse(any(name in text for name in obsolete), file)

    def test_journey_question_includes_journey_guidance(self):
        for question in ("Как вести CJM?", "Как обновить пользовательский сценарий?", "Пользовательский путь"):
            with self.subTest(question=question):
                hits, issues = guide("spec", question)
                self.assertFalse(issues)
                self.assertTrue(any(hit["path"].endswith("/journeys.md") for hit in hits))
        hits, issues = guide("spec", "шаблон CJM")
        self.assertFalse(issues)
        self.assertTrue(any(hit["path"].endswith("/assets/journey-template.md") for hit in hits))

    def test_direct_editing_requests_use_the_existing_method(self):
        for question in ("Улучши тексты", "Перепиши формулировку", "Improve this copy"):
            self.assertEqual(guide("spec", question), guide("spec", "method unslop"))
        hits, _ = guide("spec", "Как проверить текст без правок?")
        self.assertFalse(any("unslop" in hit["path"] for hit in hits))

    def test_method_lookup_is_scoped_to_one_guide(self):
        self.assertEqual(
            {c["id"] for c in CASES},
            {"triz", "systems", "ai-agents", "evaluator", "unslop"},
        )
        for case in CASES:
            with self.subTest(case=case["name"]):
                hits, issues = guide("verify", "методика " + case["name"])
                self.assertFalse(issues)
                self.assertEqual(guide("verify", "method " + case["id"]), (hits, []))
                self.assertEqual(
                    {h["path"].split("references/")[1] for h in hits},
                    {"entry.md", "verification.md", f"methods/{case['id']}/guide.md"},
                )
                self.assertIn("Not verified", str(hits))
        hits, issues = guide("spec", "методика ../../outside")
        self.assertTrue(issues)
        self.assertNotIn("outside", str(hits))
        hits, issues = guide("spec", "методики")
        self.assertFalse(issues)
        self.assertTrue(any(h["path"].endswith("methods/index.md") for h in hits))
        self.assertFalse(any(h["path"].endswith("/guide.md") for h in hits))

    def test_templates_have_no_second_leader(self):
        templates = list(METHODS.glob("*/references/artifacts.md"))
        self.assertEqual(len(templates), 4)
        for file in templates:
            text = file.read_text(encoding="utf-8")
            self.assertIn("Unless asked to write files", text)
            self.assertIn("Do not create or change `map.md` or a separate `research.md`", text)
            self.assertNotRegex(
                text, r"самостоятельном режиме|Если [^,]* ведущий,|создай .*?`map.md`|"
                      r"(?im:standalone mode|when leading|^create .*?`map.md`)"
            )

    def test_metric_loss_blocks_install_before_any_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "candidate"
            shutil.copytree(SKILLS, root / "skills")
            shutil.copytree(ROOT / "openspec/schemas", root / "openspec/schemas")
            shutil.copy2(ROOT / "install.py", root)
            (root / "docs").mkdir()
            for manual in ("reader.md", "mcp-access.md", "review.md", "dashboard-data.md"):
                shutil.copy2(ROOT / "docs" / manual, root / "docs")
            definition = (
                root
                / METHODS.relative_to(ROOT)
                / "evaluator/references/detailed/product-metrics.md"
            )
            original = definition.read_text(encoding="utf-8")
            target, backups = Path(tmp) / "skills", Path(tmp) / "backups"
            args = [
                sys.executable,
                root / "install.py",
                "--skills-dir",
                target,
                "--backup-dir",
                backups,
            ]
            definition.write_text(
                re.sub("знаменател[а-яь]*|denominators?", "", original, flags=re.I), encoding="utf-8"
            )
            result = subprocess.run(args, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Incomplete metric definition", result.stderr)
            self.assertFalse(target.exists() or backups.exists())
            definition.write_text(original, encoding="utf-8")
            subprocess.run(args, check=True, capture_output=True, timeout=30)
            self.assertEqual(
                (target / definition.relative_to(root / "skills")).read_text(
                    encoding="utf-8"
                ),
                original,
            )
