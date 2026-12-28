"""Public API examples for QA. Set NEWMAN to run the Postman client too."""

from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


EXAMPLE = Path(__file__).parent / "api-collections"
COLLECTION = EXAMPLE / "delays.postman_collection.json"
ENVIRONMENT = EXAMPLE / "local.postman_environment.json"
DATA = EXAMPLE / "cases.json"
NEWMAN = os.environ.get("NEWMAN")


class ApiCollections(unittest.TestCase):
    def start_server(self, *args):
        process = subprocess.Popen(
            [sys.executable, "-B", EXAMPLE / "server.py", "--port", "0", *args],
            stdout=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait, timeout=5)
        self.addCleanup(process.terminate)
        url = process.stdout.readline().strip()
        self.assertRegex(url, r"^http://127\.0\.0\.1:[1-9]\d*$")
        return url

    def run_collection(self, url, *args, expected=0, collection=COLLECTION):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.json"
            result = subprocess.run(
                [
                    NEWMAN,
                    "run",
                    collection,
                    "-e",
                    ENVIRONMENT,
                    "-d",
                    DATA,
                    "--env-var",
                    f"baseUrl={url}",
                    "--ignore-redirects",
                    "-r",
                    "cli,json",
                    "--reporter-json-export",
                    report,
                    *args,
                ],
                capture_output=True,
                text=True,
                timeout=30,
                env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"},
            )
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            return json.loads(report.read_text())["run"]

    @unittest.skipUnless(NEWMAN, "set NEWMAN to the Newman executable")
    def test_http_default(self):
        url = self.start_server()
        for args, count in [(("-n", "1"), 1), ((), 2)]:
            run = self.run_collection(url, *args)
            self.assertFalse(run["failures"])
            self.assertEqual(
                [entry["response"]["code"] for entry in run["executions"]],
                [200, 201, 200, 200, 204, 200] * count,
            )

    @unittest.skipUnless(NEWMAN, "set NEWMAN to the Newman executable")
    def test_eval_negative_control(self):
        url = self.start_server("--wrong-units")
        run = self.run_collection(url, "-n", "1", expected=1)
        self.assertEqual([f["error"]["test"] for f in run["failures"]], ["read.effect"])
        read = run["executions"][3]
        self.assertEqual(
            json.loads(bytes(read["response"]["stream"]["data"])),
            [{"key": "sample-a", "delay_ms": 30}],
        )
        self.assertEqual(
            [a["assertion"] for a in read["assertions"] if "error" not in a],
            ["read.status", "read.shape"],
        )
        self.assertEqual(run["executions"][-1]["item"]["name"], "verify-cleanup")

    def request(self, url, method, path, body=None):
        with closing(HTTPConnection(url.removeprefix("http://"), timeout=5)) as client:
            data = json.dumps(body) if body is not None else None
            client.request(method, path, data, {"Content-Type": "application/json"})
            response = client.getresponse()
            raw = response.read()
            return response.status, json.loads(raw) if raw else None

    def test_api_existing(self):
        """Keep unittest as the project's existing client for conflict handling."""
        url = self.start_server()
        record = {"key": "native", "delay_ms": 30000}
        self.assertEqual(self.request(url, "POST", "/delays", record), (201, record))
        self.assertEqual(
            self.request(url, "POST", "/delays", dict(record, delay_ms=30)),
            (409, {"error": "key_conflict"}),
        )
        self.assertEqual(self.request(url, "GET", "/delays"), (200, [record]))
        self.assertEqual(self.request(url, "DELETE", "/delays/native"), (204, None))
        self.assertEqual(self.request(url, "GET", "/delays"), (200, []))

    def test_examples_are_local(self):
        env = json.loads(ENVIRONMENT.read_text())
        self.assertEqual(
            [(v["key"], v["value"]) for v in env["values"]],
            [("baseUrl", "http://127.0.0.1:8765")],
        )
        for case in json.loads(DATA.read_text()):
            self.assertEqual(set(case), {"key", "delay_ms"})
            self.assertRegex(case["key"], r"^sample-[a-z]+$")
        collection = json.loads(COLLECTION.read_text())
        for item in collection["item"]:
            self.assertIn(
                item["request"]["url"],
                ("{{baseUrl}}/delays", "{{baseUrl}}/delays/{{key}}"),
            )
        instructions = (EXAMPLE / "README.md").read_text()
        for asset in (ENVIRONMENT, COLLECTION, DATA):
            self.assertIn(asset.name, instructions)

    @unittest.skipUnless(NEWMAN, "set NEWMAN to the Newman executable")
    def test_weak_collection_misses_wrong_units(self):
        collection = json.loads(COLLECTION.read_text())
        read = next(item for item in collection["item"] if item["name"] == "read")
        script = read["event"][0]["script"]["exec"]
        script[:] = [line for line in script if "read.effect" not in line]
        with tempfile.TemporaryDirectory() as tmp:
            weak = Path(tmp) / COLLECTION.name
            weak.write_text(json.dumps(collection))
            run = self.run_collection(
                self.start_server("--wrong-units"), "-n", "1", collection=weak
            )
        self.assertFalse(run["failures"])
        read = run["executions"][3]
        self.assertEqual(
            json.loads(bytes(read["response"]["stream"]["data"])),
            [{"key": "sample-a", "delay_ms": 30}],
        )

    @unittest.skipUnless(NEWMAN, "set NEWMAN to the Newman executable")
    def test_interrupted_run_preserves_preexisting_record(self):
        url = self.start_server()
        existing = {"key": "sample-a", "delay_ms": 30}
        self.assertEqual(
            self.request(url, "POST", "/delays", existing), (201, existing)
        )
        run = self.run_collection(url, "-n", "1", expected=1)
        self.assertEqual(self.request(url, "GET", "/delays"), (200, [existing]))
        self.assertEqual(
            [f["error"]["test"] for f in run["failures"]], ["prepare.empty"]
        )
