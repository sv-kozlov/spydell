import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from spydell.contracts import Contracts


def names(result):
    return {hit["name"] for hit in result["hits"]}


class ContractsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "project"
        self.root.mkdir()
        self.contracts = Contracts(self.root)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_artifacts_excluded_from_discovery_but_explicit_contracts_work(self):
        body = '{"openapi":"3.1.0","paths":{"/buy":{"get":{}}}}'
        path = "docs/.spydell/shop/artifacts/api.json"
        self.write(path, body)
        self.write("artifacts/old/swagger.json", "not a contract")
        background = self.contracts.search("GET /buy")
        self.assertFalse(background["hits"])
        self.assertFalse(background["notes"])
        self.assertIn("GET /buy", names(self.contracts.search("GET /buy", paths=[path])))
        self.write("api.json", body)
        self.assertEqual(len(self.contracts.search("GET /buy")["hits"]), 1)

    def test_q28(self):
        self.write(
            "api/types.proto",
            """syntax = "proto3";
package order.v1;
message Record {
    string status = 7;
    // string status = 8;
    string id = 9;
}""",
        )
        self.write(
            "api/service.proto",
            """
package order.v1;
import "types.proto";
message Request {}
service Orders { rpc Read(Request) returns (stream .order.v1.Record) {} }
""",
        )
        self.write(
            "other.proto", "package user.v1; message Record { string status = 3; }"
        )
        self.write(
            "consumers.yaml",
            """consumers:
- name: mobile
  operation: order.v1.Orders.Read
  version: v1
""",
        )
        ambiguous = self.contracts.search("Какие последствия у изменения status?")
        self.assertEqual(
            names(ambiguous), {"order.v1.Record.status", "user.v1.Record.status"}
        )
        self.assertIn("Неоднознач", str(ambiguous["issues"]))
        result = self.contracts.search("Изменить order.v1.Record.status?")
        self.assertEqual(result["issues"], [])
        self.assertTrue(result["notes"])
        self.assertEqual(
            names(result),
            {
                "order.v1.Record.status",
                "order.v1.Record",
                "order.v1.Orders",
                "order.v1.Orders.Read",
                "mobile",
            },
        )
        status = result["hits"][0]
        self.assertEqual(
            (status["path"], status["line"], status["number"], status["version"]),
            ("api/types.proto", 4, 7, "v1"),
        )
        self.assertEqual(result, self.contracts.search("order.v1.Record#7"))
        self.assertIn(
            "order.v1.Record.status",
            names(self.contracts.search("order.v1.Orders.Read")),
        )

    def test_import_visibility_and_reload(self):
        self.write("types.proto", "package demo; message Data { string status = 4; }")
        self.write(
            "caller.proto",
            """package demo;
import "wrapper.proto";
service API { rpc Get(Data) returns(Data); }
""",
        )
        result = self.contracts.search("demo.API.Get")
        self.assertIn("wrapper.proto", str(result["issues"]))
        self.assertNotIn("demo.Data", names(result))
        self.write("wrapper.proto", 'import "types.proto";')
        self.assertNotIn(
            "demo.API.Get", names(self.contracts.search("demo.Data.status"))
        )
        self.write("wrapper.proto", 'import public "types.proto";')
        self.assertIn("demo.API.Get", names(self.contracts.search("demo.Data.status")))
        (self.root / "types.proto").unlink()
        result = self.contracts.search("demo.API.Get")
        self.assertIn("Data", str(result["issues"]))
        self.assertNotIn("demo.Data", names(result))

    def test_nested_and_recursive(self):
        self.write(
            "types.proto",
            """package p;
message Tree {
  message Leaf { string color = 1; }
  map<string, Leaf> leaves = 1;
  repeated Tree children = 2;
  oneof choice { Leaf selected = 3; }
}
""",
        )
        result = self.contracts.search("p.Tree.Leaf.color")
        self.assertEqual(result["issues"], [])
        self.assertIn("p.Tree.leaves", names(result))
        self.assertIn("p.Tree.selected", names(result))
        self.assertEqual(len(result["hits"]), len(names(result)))

    def test_http_shared_schema(self):
        self.write(
            "openapi.yaml",
            """openapi: 3.1.0
info: {version: 2.0}
paths:
  /a:
    get:
      operationId: read
      x-consumers: [{name: app, version: 2.0}]
      responses:
        '200': {content: {application/json: {schema: {$ref: '#/components/schemas/Record'}}}}
  /b:
    post:
      responses:
        '201': {content: {application/json: {schema: {items: {$ref: '#/components/schemas/Record'}}}}}
  /c:
    put:
      requestBody: {content: {application/json: {schema: {$ref: '#/components/schemas/Other'}}}}
components:
  schemas:
    Record:
      properties:
        status: {type: string}
        child: {$ref: '#/components/schemas/Record'}
    Other: {properties: {status: {type: string}}}
""",
        )
        result = self.contracts.search("Поле Record.status версии 2.0")
        self.assertEqual(result["issues"], [])
        self.assertEqual(
            names(result),
            {"Record.status", "Record", "Record.child", "GET /a", "POST /b", "app"},
        )
        self.assertEqual(result["hits"][0]["line"], 21)
        self.assertEqual(result["hits"][0]["version"], "2.0")
        self.assertIn("Record.status", names(self.contracts.search("read")))
        self.assertIn("Other.status", names(self.contracts.search("PUT /c")))
        self.assertNotIn("Record.status", names(self.contracts.search("PUT /c")))

    def test_swagger_external_and_unresolved_refs(self):
        self.write("schema.yaml", "Row: {properties: {status: {type: number}}}")
        self.write(
            "api/swagger.json",
            json.dumps(
                {
                    "swagger": "2.0",
                    "info": {"version": "v1"},
                    "paths": {
                        "/items": {
                            "post": {
                                "x-consumers": ["web"],
                                "parameters": [
                                    {
                                        "in": "body",
                                        "schema": {"$ref": "../schema.yaml#/Row"},
                                    }
                                ],
                                "responses": {
                                    "200": {
                                        "schema": {"$ref": "missing.yaml#/Response"}
                                    }
                                },
                            }
                        }
                    },
                }
            ),
        )
        result = self.contracts.search("Row.status")
        self.assertIn("POST /items", names(result))
        self.assertIn("web", names(result))
        self.assertIn("missing.yaml#/Response", str(result["issues"]))
        self.assertIn("не указана версия", str(result["issues"]))
        self.assertEqual(self.contracts.search("другой вопрос")["issues"], [])

    def test_versions(self):
        for v in ("v1", "v2"):
            self.write(
                v + "/api.yaml",
                f"""openapi: 3.0.0
info: {{version: {v}}}
paths:
  /x:
    get:
      responses: {{'200': {{schema: {{$ref: '../schemas.yaml#/Row'}}}}}}
""",
            )
        self.write("schemas.yaml", "Row: {properties: {status: {type: string}}}")
        self.write(
            "consumers.json",
            '{"consumers":[{"name":"web","operation":"GET /x","version":"v2"}]}',
        )
        self.assertTrue(self.contracts.search("Row.status")["issues"])
        self.assertIn("v3", str(self.contracts.search("Row.status v3")["issues"]))
        self.assertNotIn("web", names(self.contracts.search("Row.status v1")))
        self.assertIn("web", names(self.contracts.search("Row.status v2")))
        self.assertNotIn("web", names(self.contracts.search("Row.status v1")))

    def test_history_change_and_explicit(self):
        self.write("openspec/changes/archive/old/types.proto", "message Old {}")
        self.write("openspec/changes/a/types.proto", "message Current {}")
        self.write("spec.yml", "swagger: 2.0\ndefinitions: {Explicit: {type: string}}")
        self.assertEqual(names(self.contracts.search("Old")), set())
        self.assertTrue(
            self.contracts.search("Old", history=True)["hits"][0]["history"]
        )
        self.assertEqual(names(self.contracts.search("Old")), set())
        self.assertFalse(self.contracts.search("Current", change="b")["hits"])
        self.assertTrue(self.contracts.search("Current", change="a")["hits"])
        self.assertFalse(self.contracts.search("Explicit")["hits"])
        self.assertTrue(self.contracts.search("Explicit", paths=["spec.yml"])["hits"])

    def test_no_outside_reads(self):
        paths = [
            "../outside.yaml",
            "secret.yaml",
            ".git/index.yaml",
            "nested/types.yaml",
            "alias.yaml",
            "alias-dir/types.yaml",
        ]
        for path in paths[:4]:
            self.write(path, "Row: {properties: {status: {type: string}}}")
        (self.root / "nested" / ".git").mkdir()
        (self.root / "alias.yaml").symlink_to(self.root.parent / "outside.yaml")
        (self.root / "alias-dir").symlink_to(self.root / "nested")
        self.write(
            "openapi.yaml",
            "openapi: 3.0.0\npaths: {/a: {get: {responses: ["
            + ",".join(
                "{$ref: '" + p + "#/Row'}"
                for p in paths + ["https://example.test/a.yaml"]
            )
            + "]}}}",
        )
        original = Path.read_text
        with patch.object(
            Path, "read_text", autospec=True, side_effect=original
        ) as reads:
            result = self.contracts.search("GET /a", paths=paths)
            self.assertEqual(
                [call.args[0] for call in reads.call_args_list],
                [self.root / "openapi.yaml"],
            )
        self.assertEqual(names(result), {"GET /a"})
        for path in paths:
            self.assertIn(path + "#/Row", str(result["issues"]))
