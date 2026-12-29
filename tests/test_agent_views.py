"""Regressions from agent-ergonomics.md."""
import tempfile
import unittest
from pathlib import Path

from spydell.index import Index


class DecisionView(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = "docs/.spydell/topic/map.md"
        self.file = self.root / self.path
        self.file.parent.mkdir(parents=True)
        self.index = Index(self.root)

    def test_owner_after_question_and_resolution(self):
        self.file.write_text("""### R1_Q1
**Status:** resolved by R2_Q2.
**№1.** First?
### R2_Q2
**Status:** owner decision.
**№2.** Second?
**Ответ владельца.** Yes.
### R3_Q3
Unrelated
""")
        result = self.index.search("R1_Q1", paths=[self.path])
        self.assertFalse(result["issues"])
        first, second = result["hits"]
        self.assertEqual(first["decision"]["resolved_by"], "R2_Q2")
        self.assertIsNone(first["decision"]["answer"])
        self.assertEqual(second["decision"]["answer"], "Yes.")
        self.assertEqual(second["decision"]["answer_line"], 7)
        self.assertNotIn("Unrelated", str(result))
        self.assertIn("Yes.", self.index.search("№2")["hits"][0]["text"])

    def test_chain_keeps_scope_and_detects_loops(self):
        self.file.write_text("### R1_Q1\n**Status:** resolved by R2_Q2.\n### R2_Q2\n**Status:** resolved by R1_Q1.")
        self.assertIn("цикл", str(self.index.search("R1_Q1")["issues"]))
        self.file.write_text("### R1_Q1\n**Status:** resolved by R2_Q2.")
        other = self.root / "docs/.spydell/other/map.md"
        other.parent.mkdir()
        other.write_text("### R2_Q2\nWrong initiative")
        result = self.index.search("R1_Q1")
        self.assertTrue(result["issues"])
        self.assertNotIn("Wrong initiative", str(result))

    def test_explicit_replacement_and_inline_answer(self):
        self.file.write_text("### R1_Q1\n**Status:** answered. Владелец — «Да».\nSupersedes R0_Q2.\n**№1.** See R8_Q3.")
        hit = self.index.search("R1_Q1")["hits"][0]["decision"]
        self.assertEqual(hit["supersedes"], ["R0_Q2"])
        self.assertIn("Да", hit["answer"])


class Operations(unittest.TestCase):
    def test_summary_requires_build_and_points_to_verify(self):
        from spydell.mcp_adapter import RequestError, resolve
        with self.assertRaises(RequestError) as error:
            resolve("execute", dict(operation="summary", arguments={"change": "demo"}))
        self.assertEqual(error.exception.detail["field"], "build")
        self.assertIn("verify", error.exception.detail["hint"])

    def test_update_respects_matrix_deny(self):
        from spydell.mcp_access import Policy
        policy = Policy("test", deny=frozenset({"matrix"}))
        self.assertTrue(policy.allowed("action", {"action": "update"}))
        self.assertFalse(policy.allowed("action", {"action": "update", "include_matrix": True}))
