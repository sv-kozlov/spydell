"""Disposable, loopback-only provider of the teaching contract delays/v1."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re


class Delays(BaseHTTPRequestHandler):
    def reply(self, status, value=None):
        body = b"" if value is None else json.dumps(value).encode()
        self.send_response(status)
        if body:
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/delays":
            return self.reply(404)
        rows = list(self.server.records.values())
        if self.server.wrong_units:
            rows = [dict(row, delay_ms=row["delay_ms"] // 1000) for row in rows]
        self.reply(200, rows)

    def do_POST(self):
        if self.path != "/delays":
            return self.reply(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                return self.reply(400)
            record = json.loads(self.rfile.read(size))
        except ValueError:
            return self.reply(400)
        if not (isinstance(record, dict) and set(record) == {"key", "delay_ms"}
                and isinstance(record["key"], str) and re.fullmatch(r"[a-z0-9-]{1,32}", record["key"])
                and type(record["delay_ms"]) is int and record["delay_ms"] > 0):
            return self.reply(400)
        key = record["key"]
        if key in self.server.records:
            saved = self.server.records[key]
            if saved != record:
                return self.reply(409, {"error": "key_conflict"})
            return self.reply(200, saved)
        self.server.records[key] = record
        self.reply(201, record)

    def do_DELETE(self):
        match = re.fullmatch(r"/delays/([a-z0-9-]+)", self.path)
        if not match or self.server.records.pop(match[1], None) is None:
            return self.reply(404)
        self.reply(204)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--wrong-units", action="store_true",
                        help="Return seconds in delay_ms on GET for negative control")
    options = parser.parse_args()
    with HTTPServer(("127.0.0.1", options.port), Delays) as server:
        server.records = {}
        server.wrong_units = options.wrong_units
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
