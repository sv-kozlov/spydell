"""Executable examples for the profile guides. These do not simulate an agent."""

import json
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from spydell.contracts import Contracts

GUIDE = (
    Path(__file__).resolve().parents[1] / "skills/spydell/references/profiles-s03.md"
)


def replay(db, *, lost_after_commit, deduplicate=True):
    """Client repeats the same operation after a missing response."""
    key = "r-17"
    db.execute("CREATE TABLE records (request TEXT, owner TEXT)")
    db.execute("INSERT INTO records VALUES ('r-18','другой')")
    db.commit()

    def count():
        return db.execute(
            "SELECT COUNT(*) FROM records WHERE request=?", (key,)
        ).fetchone()[0]

    def submit(*, interrupted=False):
        with db:
            if not deduplicate or not count():
                db.execute("INSERT INTO records VALUES (?, 'я')", (key,))
            if interrupted:
                raise TimeoutError
        return db.execute(
            "SELECT owner FROM records WHERE request=?", (key,)
        ).fetchone()[0]

    try:
        submit(interrupted=not lost_after_commit)
        raise TimeoutError  # ответ потерян уже после фиксации
    except TimeoutError:
        screen = "Проверяем сохранение"
    before = count()
    owner = submit()
    return before, count(), "Своя запись" if owner == "я" else screen


class S03(unittest.TestCase):
    def test_loss_before_and_after_commit(self):
        guide = GUIDE.read_text()
        for label, original in (
            ("Before the write", "До записи"),
            ("After the write but before the response", "После записи до ответа"),
            ("Person's own record", "Своя запись"),
            ("save contract", "контракт сохранения"),
        ):
            guide = guide.replace(label, original)
        rows = re.findall(
            r"^\| (До записи|После записи до ответа) \| (\d+) \| (\d+) \| (.+?) \|$",
            guide,
            re.MULTILINE,
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            {row[0] for row in rows}, {"До записи", "После записи до ответа"}
        )
        version = re.search(r"контракт сохранения (v\d+)", guide)[1]
        for failure, before, after, screen in rows:
            expected = int(before), int(after), screen
            for client, server, dedup in [
                ("v2", "v2", True),
                ("v1", "v1", True),
                ("v2", "v1", True),
                ("v2", "v2", False),
            ]:
                with self.subTest(
                    failure=failure, client=client, server=server, dedup=dedup
                ):
                    committed = failure.startswith("После")
                    with closing(sqlite3.connect(":memory:")) as db:
                        actual = replay(
                            db, lost_after_commit=committed, deduplicate=dedup
                        )
                    self.assertEqual(actual[2], "Своя запись")
                    if committed and not dedup:
                        self.assertEqual(actual[1], 2)
                    accepted = client == server == version and actual == expected
                    self.assertEqual(
                        accepted, client == server == "v2" and (dedup or not committed)
                    )

    def test_interrupted_migration_restores_old_reader_and_data(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(
                "CREATE TABLE orders (id INT); INSERT INTO orders VALUES (7);"
            )

            def old_reader():
                return db.execute("SELECT id FROM orders").fetchall()

            baseline = old_reader()
            with self.assertRaisesRegex(sqlite3.OperationalError, "no such table"), db:
                db.execute("BEGIN")
                db.execute("ALTER TABLE orders RENAME TO incoming")
                db.execute("DELETE FROM incoming")
                old_reader()
            self.assertEqual(old_reader(), baseline)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))


class ContractExamples(unittest.TestCase):
    def test_published_view_old_request_and_unchanged_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for version, unit, required in [("v1", "s", []), ("v2", "ms", ["key"])]:
                schema = {
                    "type": "object",
                    "required": required,
                    "properties": {
                        "key": {"type": "string"},
                        "delay": {"type": "integer", "description": unit},
                    },
                }
                post = {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/Record"}
                            }
                        }
                    },
                    "responses": {"200": {"description": "OK"}},
                }
                document = {
                    "openapi": "3.1.0",
                    "info": {"version": version, "title": "Сохранение"},
                    "paths": {"/records": {"post": post}},
                    "components": {"schemas": {"Record": schema}},
                }
                (root / f"openapi-{version}.json").write_text(json.dumps(document))
            (root / "swagger-ui.html").write_text(
                'SwaggerUIBundle({url:"openapi-v1.json"})'
            )
            loaded = re.search(
                r'url:"([^"]+)"', (root / "swagger-ui.html").read_text()
            )[1]
            published = json.loads((root / loaded).read_text())
            self.assertEqual(published["info"]["version"], "v1")

            def resolve(version):
                result = Contracts(root).search(f"Record.delay {version}")
                hits = {hit["name"]: hit for hit in result["hits"]}
                source = hits["POST /records"]["path"]
                self.assertEqual(source, hits["Record.delay"]["path"])
                return json.loads((root / source).read_text())["components"]["schemas"][
                    "Record"
                ]

            old, new = resolve("v1"), resolve("v2")
            self.assertEqual(published["components"]["schemas"]["Record"], old)
            self.assertNotEqual(published["components"]["schemas"]["Record"], new)
            request = {"delay": 30}
            self.assertFalse(set(old["required"]) - request.keys())
            self.assertEqual(set(new["required"]) - request.keys(), {"key"})

            def seconds(schema):
                field = schema["properties"]["delay"]
                self.assertEqual(field["type"], "integer")
                return request["delay"] * {"s": 1, "ms": 0.001}[field["description"]]

            self.assertEqual((seconds(old), seconds(new)), (30, 0.03))

    def test_same_protobuf_bytes_different_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "record.proto"
            key, value = bytes([0x38, 30])  # поле 7, varint 30
            number = key >> 3

            def decode(field):
                source.write_text(
                    f'syntax = "proto3"; package p; message Record {{ {field} }}'
                )
                hits = Contracts(root).search(f"p.Record#{number}")["hits"]
                return {h["name"]: value for h in hits if h.get("number") == number}

            self.assertEqual(decode("int32 delay = 7;"), {"p.Record.delay": 30})
            self.assertEqual(decode("int32 count = 7;"), {"p.Record.count": 30})
            self.assertEqual(decode("reserved 7; int32 count = 8;"), {})
