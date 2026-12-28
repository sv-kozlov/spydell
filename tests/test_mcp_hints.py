"""Delivery receipts with a real isolated SQLite file and a second process."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from spydell.mcp_catalog import REGISTRY
from spydell.mcp_hints import reserve

PLAN = ("next", "dependencies", "readiness")
IMPLEMENT = ("readiness", "dependencies", "coverage")
ANNA = ("copy-a", "thread-anna", "qa")
BORIS = ("copy-a", "thread-boris", "qa")


class Hints(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.db = self.home / ".local/state/spydell/mcp/hints.sqlite"

    def rows(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute("SELECT * FROM hints").fetchall()

    def deliver(self, keys, address=ANNA, **kwargs):
        with reserve(*address, **kwargs) as delivery:
            self.assertIsNone(delivery.reason)
            selection = delivery.select(keys)
            self.assertEqual(delivery.pairs, tuple((k, REGISTRY[k].version) for k in selection))
            self.assertTrue(delivery.confirm())
            self.assertTrue(delivery.confirm())
            return selection

    def test_receiver_history(self):
        self.assertEqual(self.deliver(PLAN), PLAN)
        self.assertEqual(self.deliver(IMPLEMENT), ("coverage",))
        self.assertEqual(self.deliver(IMPLEMENT, BORIS), IMPLEMENT)
        self.assertEqual(self.deliver(PLAN, BORIS), ("next",))
        self.assertEqual(self.deliver(PLAN), ())
        self.assertEqual(len(self.rows()), 8)
        self.assertEqual(self.deliver(PLAN, ("copy-b", *ANNA[1:])), PLAN)
        self.assertEqual(self.deliver(PLAN, (*ANNA[:2], "other")), PLAN)
        self.assertEqual(self.deliver(PLAN, client="other"), PLAN)

    def test_delivery_scope(self):
        with reserve(*ANNA) as delivery:
            self.assertEqual(delivery.select(PLAN), PLAN)
            self.assertEqual(self.rows(), [])
        self.assertFalse(delivery.confirm())
        self.assertEqual(self.rows(), [])
        with reserve(*ANNA) as retry:
            self.assertEqual(retry.select(PLAN), PLAN)
            with self.assertRaises(RuntimeError), reserve(*BORIS) as cancelled:
                cancelled.select(IMPLEMENT)
                raise RuntimeError("cancel")
        self.assertEqual(self.deliver(IMPLEMENT, BORIS), IMPLEMENT)
        self.assertEqual(self.deliver(PLAN), PLAN)

    def test_explicit_page_and_limit(self):
        with reserve(*ANNA) as delivery:
            delivery.page([["coverage", REGISTRY["coverage"].version]])
            self.assertTrue(delivery.confirm())
        keys = ("coverage", "matrix", "matrix", "test.inventory", "test.plan", "ask")
        self.assertEqual(self.deliver(keys), ("matrix", "test.inventory", "test.plan"))
        self.assertEqual(self.deliver(keys), ("ask",))

    def test_contract_change(self):
        self.deliver(PLAN)
        updated = replace(REGISTRY["next"], schema={"new": True})
        with patch.dict(REGISTRY, next=updated):
            self.assertEqual(self.deliver(PLAN), ("next",))
            self.assertEqual(self.deliver(PLAN), ())
        self.assertEqual(self.deliver(PLAN), ())
        self.assertEqual(len(self.rows()), 4)

    def test_opaque_receipts_and_expiry(self):
        ttl = 30 * 24 * 60 * 60
        with patch("spydell.mcp_hints.time", return_value=100) as clock:
            with reserve(*ANNA) as delivery:
                delivery.select(PLAN)
                clock.return_value = 200
                delivery.confirm()
                clock.return_value = 300
                delivery.confirm()
            rows = self.rows()
            self.assertEqual(len(rows), 3)
            for identity, key, version, received in rows:
                self.assertEqual(len(identity), 64)
                self.assertEqual(version, REGISTRY[key].version)
                self.assertEqual(received, 200)
            for value in ANNA[:2]:
                self.assertNotIn(value.encode(), self.db.read_bytes())
            clock.return_value = 200 + ttl - 0.1
            self.assertEqual(self.deliver(PLAN), ())
            clock.return_value = 200 + ttl
            self.assertEqual(len(self.rows()), 3)
            with reserve(*BORIS):
                self.assertEqual(self.rows(), [])
            self.assertEqual(self.deliver(PLAN), PLAN)

    def test_cleanup_before_confirm(self):
        with patch("spydell.mcp_hints.time", return_value=100) as clock:
            self.deliver(PLAN)
            with reserve(*BORIS) as delivery:
                delivery.select(("coverage",))
                clock.return_value += 30 * 86400
                self.assertTrue(delivery.confirm())
        self.assertEqual([row[1] for row in self.rows()], ["coverage"])

    def test_anonymous(self):
        for address in (("copy", None, "qa"), ("copy", "thread", ""), ("copy", " ", "qa")):
            with reserve(*address) as delivery:
                self.assertEqual(delivery.reason, "anonymous")
                self.assertEqual(delivery.select(PLAN), ())
                self.assertFalse(delivery.confirm())
        self.assertFalse(self.db.parent.exists())

    def test_storage_unavailable(self):
        self.db.parent.mkdir(parents=True)
        self.db.write_bytes(b"broken")
        self.db.chmod(0o600)
        with reserve(*ANNA) as delivery:
            self.assertEqual(delivery.reason, "history_unavailable")
            self.assertEqual(delivery.select(PLAN), ())
            self.assertFalse(delivery.confirm())
        self.assertEqual(self.db.read_bytes(), b"broken")

    def test_no_project_or_symlink(self):
        with reserve(*ANNA, roots=(self.home,)) as delivery:
            self.assertEqual(delivery.reason, "history_unavailable")
        self.assertFalse(self.db.parent.exists())
        project = self.home / "work"
        project.mkdir()
        (self.home / ".local").symlink_to(project, target_is_directory=True)
        with reserve(*ANNA) as delivery:
            self.assertEqual(delivery.reason, "history_unavailable")
        self.assertEqual(list(project.iterdir()), [])

    def test_parallel_and_restart(self):
        def probe():
            return subprocess.check_output(
                [
                    sys.executable,
                    "-c",
                    """
from spydell.mcp_hints import reserve
with reserve("copy-a", "thread-anna", "qa") as d:
    print(d.reason or d.select(("next", "coverage")))
""",
                ],
                text=True,
                timeout=10,
            ).strip()

        with reserve(*ANNA) as first:
            first.select(PLAN)
            self.assertEqual(probe(), "busy")
            self.assertEqual(self.deliver(PLAN, BORIS), PLAN)
            self.assertTrue(first.confirm())
        self.assertEqual(probe(), "('coverage',)")

    def test_receipt_must_be_bound_once(self):
        with reserve(*ANNA) as delivery:
            with self.assertRaises(ValueError):
                delivery.page([["next", "obsolete"]])
            self.assertEqual(delivery.select(PLAN, limit=1), ("next",))
            with self.assertRaises(ValueError):
                delivery.page([["coverage", REGISTRY["coverage"].version]])
            self.assertTrue(delivery.confirm())
        self.assertEqual(self.deliver(PLAN), ("dependencies", "readiness"))

    def test_storage_changes_while_waiting(self):
        with reserve(*ANNA) as delivery:
            delivery.select(PLAN)
            self.db.write_bytes(b"broken")
            self.assertFalse(delivery.confirm())
            self.assertEqual(delivery.reason, "history_unavailable")
        self.assertEqual(self.db.read_bytes(), b"broken")
        self.db.unlink()
        self.assertEqual(self.deliver(PLAN), PLAN)

    def test_lost_directory_does_not_remove_new_lock(self):
        with reserve(*ANNA) as delivery:
            delivery.select(PLAN)
            self.db.parent.rename(self.home / "previous")
            with reserve(*ANNA) as other:
                self.assertFalse(delivery.confirm())
                with reserve(*ANNA) as third:
                    self.assertEqual(third.reason, "busy")
                self.assertEqual(other.select(PLAN), PLAN)
