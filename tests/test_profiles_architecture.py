"""Reproduce the architecture profile examples on a disposable EXT 2 model."""

import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/spydell-architecture"


def diagnose(check):
    """Both observations are required. A failed launch is not a detected violation."""
    try:
        if check("import datetime"):
            return "ложная тревога"
        return "подтверждено" if check("import sqlite3") == "sqlite3" else "пропуск"
    except OSError:
        return "сбой запуска"


class Boundaries(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.model = self.root / "project.arch"
        self.original = (SKILL / "assets/model.arch").read_text()

    def invoke(self, *args):
        return subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(SKILL / "scripts/generate.py"),
                "--model",
                str(self.model),
                *args,
            ],
            text=True,
            timeout=15,
        )

    def test_extend_path_and_inspect_existing_model_without_generation(self):
        path = self.original.replace(
            "    DEP: backend/Domain",
            "    DEP: backend/Domain\n    CALL: backend/Queue",
        )
        path += """
CONT: workers
  PROJECT_REF: shop
  PATH: workers
  LABEL: Получатели
  KIND: service
  DESC: Подписчики
  MOD: Store
    LABEL: Хранилище
    BND: Сохраняет задание
    FILE: store.py
    CHECK: store
"""
        path = path.replace(
            "RULE: domain-no-entry",
            """
  MOD: Queue
    LABEL: Очередь
    BND: Передаёт задание
    FILE: queue.py
    CHECK: jobs
    CALL: workers/Store

RULE: domain-no-entry""",
        )
        self.model.write_text(path)
        first = json.loads(self.invoke("--context", "backend/Queue"))
        self.assertEqual(first["used_by"], ["backend/Entry"])
        self.assertEqual(first["calls"], ["workers/Store"])
        second = (
            path.replace("CALL: workers/Store", "CALL: workers/Store; workers/Notify")
            + """
  MOD: Notify
    LABEL: Уведомления
    BND: Уведомляет потребителя
    FILE: notify.py
    CHECK: notify
"""
        )
        self.model.write_text(second)
        expanded = json.loads(self.invoke("--context", "backend/Queue"))
        self.assertCountEqual(expanded["calls"], ["workers/Store", "workers/Notify"])
        self.assertEqual(expanded["used_by"], first["used_by"])
        overview = self.invoke("--map")
        self.assertCountEqual(
            [row.split()[0] for row in overview.splitlines()[1:]],
            [
                "backend/Entry",
                "backend/Domain",
                "backend/Queue",
                "workers/Store",
                "workers/Notify",
            ],
        )
        self.assertEqual(self.model.read_text(), second)
        self.assertEqual(list(self.root.iterdir()), [self.model])

    def test_existing_generated_and_manual_controls(self):
        self.model.write_text(self.original)
        existing = json.loads(self.invoke("--context", "backend/Domain"))
        target = existing["rules"]["domain-no-db"]["TO"]
        self.assertEqual(target, "sqlite3")
        self.assertFalse((self.root / "generated").exists())
        self.invoke()
        policy = json.loads(
            (self.root / "generated/easement/backend/easement.yml").read_text()
        )
        forbidden = {x["name"] for x in policy["rules"]["domain"]["forbid_external"]}

        # Small local stand-in for the two example imports, not a run of Easement.
        def import_rule(source):
            return next(
                (
                    alias.name
                    for node in ast.walk(ast.parse(source))
                    if isinstance(node, ast.Import)
                    for alias in node.names
                    if alias.name in forbidden
                ),
                None,
            )

        self.assertEqual(diagnose(import_rule), "подтверждено")
        # Expected observations from manual review of the two one-line examples.
        review = {"import datetime": None, "import sqlite3": target}
        self.assertEqual(diagnose(review.__getitem__), "подтверждено")
        self.assertEqual(diagnose(lambda _: None), "пропуск")
        self.assertEqual(diagnose(lambda _: target), "ложная тревога")
        self.assertEqual(
            diagnose(lambda s: "other" if target in s else None), "пропуск"
        )

        def broken(_):
            raise FileNotFoundError

        self.assertEqual(diagnose(broken), "сбой запуска")
