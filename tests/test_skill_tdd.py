"""Contract checks plus a real counterexample, without calling a model."""
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TDD(unittest.TestCase):
    def setUp(self):
        skill = (ROOT / "skills/spydell-implement/SKILL.md").read_text()
        self.assertIn("references/tdd.md", skill)
        self.rules = (ROOT / "skills/spydell-implement/references/tdd.md").read_text()
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_eval_tdd_wrong_red(self):
        with self.assertRaisesRegex(sqlite3.OperationalError, "no such table"):
            self.db.execute("insert into notes values (1)")
        self.assertIn("blocked", self.rules)

    def test_eval_tdd_already_green(self):
        self.assertEqual(self.count([1]), 1)
        self.assertIn("refactoring", self.rules)
        self.assertIn("counterexample", self.rules)

    def count(self, requests, unique=False):
        self.db.execute("create table notes(id integer"+(" primary key" if unique else "")+")")
        self.db.executemany("insert or ignore into notes values (?)", [(i,) for i in requests])
        return self.db.execute("select count(*) from notes").fetchone()[0]

    def test_eval_real_boundary(self):
        self.assertEqual(len(set([1,1])),1)
        self.assertEqual(self.count([1,1]),2)
        self.assertIn("test double",self.rules)

    def test_eval_tdd_retest(self):
        self.assertEqual(self.count([1,1]),2)
        self.db.execute("drop table notes")
        self.assertEqual(self.count([1,1],True),1)
        self.db.execute("drop table notes")
        self.assertEqual(self.count([1,2],True),2)
        self.assertIn("after review",self.rules)
