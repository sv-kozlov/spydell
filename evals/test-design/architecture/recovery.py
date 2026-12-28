"""Два повтора после остановки процесса. Один файл SQLite на вариант."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from time import monotonic_ns


def create_order(path, barrier=None):
    with closing(sqlite3.connect(path)) as db:
        if barrier:
            barrier.wait(timeout=5)
        db.execute("INSERT INTO orders (op) VALUES ('K') ON CONFLICT DO NOTHING")
        db.commit()
        if barrier is None:
            os._exit(17)  # Заказ зафиксирован. Процесс не успевает вернуть номер.
        return db.execute("SELECT id FROM orders WHERE op = 'K'").fetchone()[0]


def trial(unique):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "orders.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, op TEXT NOT NULL)")
            if unique:
                db.execute("CREATE UNIQUE INDEX one_order ON orders(op)")
        first = subprocess.run([sys.executable, __file__, path], timeout=5)
        if first.returncode != 17:
            raise RuntimeError(f"Не достигнута точка остановки, код {first.returncode}")
        start = monotonic_ns()
        pair = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as workers:
            attempts = [workers.submit(create_order, path, pair) for _ in range(2)]
            replies = [attempt.result() for attempt in attempts]
        with closing(sqlite3.connect(path)) as db:
            orders = [row[0] for row in db.execute("SELECT id FROM orders ORDER BY id")]
        elapsed_ms = (monotonic_ns() - start) / 1_000_000
        valid = len(orders) == 1 and replies == orders * 2
        return dict(orders=orders, replies=replies, elapsed_ms=elapsed_ms,
                    assessment="observed" if valid else "invalid")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        create_order(sys.argv[1])
    print(json.dumps({"unprotected": trial(False), "protected": trial(True)}))
