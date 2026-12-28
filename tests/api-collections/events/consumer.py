"""Local delay ledger. Read a JSON batch on stdin. Empty batch reads the balance."""

import json
import sqlite3
import sys
from contextlib import closing


def receive(db, event):
    seq = event["seq"]
    last = db.execute("SELECT COALESCE(MAX(seq), 0) FROM delays").fetchone()[0]
    if seq <= last:
        return "duplicate"
    if seq != last + 1:
        return "out_of_order"
    with db:
        db.execute("INSERT INTO delays VALUES (?, ?)", (seq, event["delay_ms"]))
    return "accepted"


if __name__ == "__main__":
    with closing(sqlite3.connect(sys.argv[1])) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS delays(seq INTEGER PRIMARY KEY, ms INTEGER)"
        )
        receipts = [receive(db, item) for item in json.load(sys.stdin)]
        total = db.execute("SELECT COALESCE(SUM(ms), 0) FROM delays").fetchone()[0]
        print(json.dumps({"receipts": receipts, "total_ms": total}))
