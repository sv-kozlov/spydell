"""strengthen-testing 2.2. Проверки учебных примеров, без оценки ответа агента."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/spydell-architecture"
CASES = ROOT / "evals/test-design/architecture"


class ArchitectureSkill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        output = subprocess.check_output(
            [sys.executable, str(CASES / "recovery.py")], text=True, timeout=20
        )
        cls.recovery = json.loads(output)

    def test_eval_concurrent_recovery(self):
        self.assertIn("(references/recovery.md)", (SKILL / "SKILL.md").read_text())
        self.assertTrue((SKILL / "references/recovery.md").is_file())
        result = self.recovery
        self.assertEqual(result["protected"]["orders"], [1])
        self.assertEqual(result["protected"]["replies"], [1, 1])
        self.assertEqual(result["unprotected"]["orders"], [1, 2, 3])

    def test_eval_architecture_control(self):
        # Действующий генератор модели. Два повреждения только в памяти.
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "model.arch"
            model.write_text((SKILL / "assets/model.arch").read_text())
            subprocess.run([sys.executable, str(SKILL / "scripts/generate.py"),
                            "--model", str(model)], check=True, capture_output=True)
            policy = Path(tmp) / "generated/easement/backend/easement.yml"
            rules = json.loads(policy.read_text())["rules"]

        def controls():
            forbidden = {x["name"] for x in rules["domain"].get("must_not_depend_on", [])}
            return ("entry" in forbidden, "domain" in rules["entry"]["may_depend_on"])

        self.assertEqual(controls(), (True, True))
        deny = rules["domain"].pop("must_not_depend_on")
        self.assertEqual(controls(), (False, True))
        rules["domain"]["must_not_depend_on"] = deny
        rules["entry"]["may_depend_on"].remove("domain")
        self.assertEqual(controls(), (True, False))
        guide = (SKILL / "references/verification.md").read_text()
        self.assertIn("Domain → Entry", guide)
        self.assertIn("Entry → Domain", guide)

    def test_eval_quality_budget(self):
        result = self.recovery
        measured = result["protected"]
        self.assertGreater(measured["elapsed_ms"], 0)
        self.assertEqual(measured["assessment"], "observed")
        self.assertEqual(result["unprotected"]["assessment"], "invalid")
        self.assertIn("## Бюджет восстановления", (SKILL / "references/recovery.md").read_text())
