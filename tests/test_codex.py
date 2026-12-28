"""Codex accepts the exact shipped instructions before a turn can start."""

import copy
import json
import unittest
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock

from spydell import assignments
from spydell.codex import Harness, Protocol


def fixture():
    assignment = assignments.prepare("verify", ["user"], "Task", [], True)
    return dict(complete=True, authorized=False, issues=[], mode="full", version="v1",
                task={"done": False}, assignment=assignment)


class CodexDelivery(unittest.TestCase):
    def setUp(self):
        self.rpc = Mock()
        self.rpc.request.return_value = {}
        self.session = Harness(self.rpc, "t1")

    def test_codex_preflight(self):
        for fault in ("missing", "hash", "extra", "incomplete", "unknown", "wrong_action"):
            v = fixture()
            a = v["assignment"]
            if fault == "missing":
                a["instructions"].popitem()
            if fault == "hash":
                a["instructions"]["spydell-verify/SKILL.md"] += "changed"
            if fault == "extra":
                a["sources"]["../outside"] = "x"
            if fault == "unknown":
                a["profiles"] = ["other"]
            if fault == "incomplete":
                v["complete"] = False
            if fault == "wrong_action":
                a["action"] = "spec"
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                self.session.prepare(v)
        self.rpc.request.assert_not_called()
        self.rpc.request.side_effect = ValueError("refused")
        with self.assertRaises(ValueError):
            self.session.prepare(fixture())
        self.assertFalse(self.session.loaded)
        self.assertIsNone(self.session.previous)

    def test_codex_protocol(self):
        out = StringIO()
        source = StringIO('{"method":"notice","params":{}}\n{"id":1,"result":{}}\n'
                          '{"id":2,"error":{"message":"unsupported"}}\n')
        p = Protocol(SimpleNamespace(stdin=out, stdout=source))
        self.assertEqual(p.request("thread/inject_items", {}), {})
        self.assertEqual(p.event()["method"], "notice")
        self.assertEqual(json.loads(out.getvalue())["method"], "thread/inject_items")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            p.request("thread/inject_items", {})
        with self.assertRaises(ValueError):
            p.event()

    def test_codex_session(self):
        v = fixture()
        initial = copy.deepcopy(v)
        payload, receipt = self.session.prepare(v)
        self.assertEqual(v, initial)
        self.assertEqual(set(receipt["sent"]), {"spydell-verify/SKILL.md", "spydell-qa/SKILL.md",
                                                "spydell/references/engineering.md",
                                                "spydell/references/profiles-user.md"})
        self.assertNotIn("instructions", payload["assignment"])
        self.assertNotIn("sources", payload["assignment"])
        method, request = self.rpc.request.call_args.args
        self.assertEqual(method, "thread/inject_items")
        self.assertEqual(request["threadId"], "t1")
        self.assertEqual(request["items"][0]["role"], "user")
        text = request["items"][0]["content"][0]["text"]
        for body in v["assignment"]["instructions"].values():
            self.assertEqual(text.count(body), 1)
        self.session.confirm(v, receipt)
        again = fixture()
        again["mode"] = "unchanged"
        for key in ("instructions", "sources"):
            again["assignment"].pop(key)
        again["assignment"]["delivery"] = "unchanged"
        self.assertFalse(self.session.prepare(again)[1]["sent"])
        self.rpc.request.assert_called_once()
        mixed = fixture()
        mixed["assignment"] = assignments.prepare("verify", ["user", "contract"],
            "[required-skills.verify: spydell-qa, spydell-ui-review]", [], True)
        mixed["version"] = "v2"
        receipt = self.session.prepare(mixed)[1]
        self.assertEqual(set(receipt["sent"]), {"spydell-ui-review/SKILL.md",
                                                "spydell/references/profiles-contract.md"})
        self.assertEqual(set(receipt["reused"]), set(initial["assignment"]["sources"]))
        fresh = Harness(self.rpc, "t2")
        with self.assertRaises(ValueError):
            fresh.prepare(again)
        self.assertEqual(set(fresh.prepare(fixture())[1]["sent"]), set(initial["assignment"]["sources"]))

    def test_codex_compaction(self):
        v = fixture()
        _, receipt = self.session.prepare(v)
        self.session.confirm(v, receipt)
        self.assertEqual(self.session.previous, "v1")
        self.assertFalse(self.session.compacted({"method":"thread/compacted","params":{"threadId":"t2"}}))
        for event in ({"method":"thread/compacted","params":{"threadId":"t1"}},
                      {"method":"item/completed","params":{"threadId":"t1","item":{"type":"contextCompaction"}}}):
            self.assertTrue(self.session.compacted(event))
            self.assertIsNone(self.session.previous)
            self.assertFalse(self.session.loaded)
            self.session.confirm(v, receipt)
            self.assertIsNone(self.session.previous)
            _, receipt = self.session.prepare(v)
            self.assertEqual(set(receipt["sent"]), set(v["assignment"]["sources"]))
            self.session.confirm(v, receipt)
        body = next(iter(v["assignment"]["instructions"].values()))
        self.assertEqual(self.session.rereads("ok"), [])
        self.assertEqual(self.session.rereads(body), ["spydell-verify/SKILL.md"])

    def test_codex_turn(self):
        reader = Mock()
        reader.call.return_value = fixture()
        opts = dict(operation="handoff", change="demo", task="1.1", action="verify", goal="Review")
        for bad in ({"operation":"resource"}, {"previous":"v1"}, {"session":"foreign"},
                    {"include_instructions": True}, {"action":[]}, {"task":None}):
            with self.assertRaises(ValueError):
                self.session.turn(reader, opts | bad)
        writable = Harness(self.rpc, "t2", writable=True)
        reader.prepare_write.return_value = fixture(), Mock()
        with self.assertRaises(ValueError):
            writable.turn(reader, opts)
        with self.assertRaises(ValueError):
            writable.turn(reader, opts | {"action":"implement"})
        self.rpc.request.assert_not_called()
        self.rpc.request.side_effect = [{}, {"turn":{"id":"a"}}]
        body = next(iter(fixture()["assignment"]["instructions"].values()))
        self.rpc.event.side_effect = [
            {"method":"item/completed", "params":{"threadId":"t1", "turnId":"a", "item":{
                "type":"commandExecution", "aggregatedOutput":body}}},
            {"method":"turn/completed","params":{"threadId":"t1","turn":{"id":"a","status":"completed"}}},
        ]
        result = self.session.turn(reader, opts)
        self.assertFalse(result["delivery_ok"])
        self.assertEqual(result["rereads"], ["spydell-verify/SKILL.md"])
        self.assertEqual([x.args[0] for x in self.rpc.request.call_args_list],
                         ["thread/inject_items", "turn/start"])
        self.assertNotIn(body, self.rpc.request.call_args.args[1]["input"][0]["text"])
        self.rpc.request.side_effect = [{"turn":{"id":"b"}}]
        self.rpc.event.side_effect = [
            {"method":"thread/compacted","params":{"threadId":"t1","turnId":"b"}},
            {"method":"turn/completed","params":{"threadId":"t1","turn":{"id":"b","status":"completed"}}},
        ]
        result = self.session.turn(reader, opts)
        self.assertFalse(result["delivery_ok"])
        self.assertEqual(result["delivery"]["sent"], {})
        self.assertIsNone(self.session.previous)
        self.assertFalse(self.session.loaded)

    def test_interview_signals_are_checked_locally_after_the_answer(self):
        opts = dict(operation="handoff", change="demo", task="1.1", action="verify", goal="Review")
        for interview, answer in ((True, "Павел отмечает, что данные не утекают."),
                                  (True, "Обычный ответ."),
                                  (False, "Павел отмечает, что данные не утекают."),
                                  (True, "О" * 20001),
                                  (True, " " * 20000 + "Павел отмечает")):
            with self.subTest(interview=interview, length=len(answer), answer=answer[:30]):
                view = fixture()
                if interview:
                    view["assignment"] = assignments.prepare(
                        "verify", ["user"], "[required-skills.verify: spydell-grilling]", [], True)
                reader, rpc = Mock(), Mock()
                reader.call.return_value = view
                rpc.request.side_effect = [{}, {"turn": {"id": "a"}}]
                rpc.event.side_effect = [
                    {"method": "item/completed", "params": {"threadId": "t1", "turnId": "a",
                     "item": {"type": "agentMessage", "text": answer}}},
                    {"method": "turn/completed", "params": {"threadId": "t1",
                     "turn": {"id": "a", "status": "completed"}}},
                ]
                result = Harness(rpc, "t1").turn(reader, opts)
                self.assertEqual(result["answer"], answer)
                self.assertEqual([x.args[0] for x in rpc.request.call_args_list],
                                 ["thread/inject_items", "turn/start"])
                prompt = rpc.request.call_args.args[1]["input"][0]["text"]
                self.assertEqual("Локальные сигналы готового ответа" in prompt, interview)
                if interview and len(answer) > 20000:
                    self.assertTrue(result["interview_review"]["truncated"])
                elif interview and "Павел" in answer:
                    review = result["interview_review"]
                    self.assertEqual(review["scope"], "lexical_only")
                    self.assertEqual([s["text"] for s in review["signals"]],
                                     ["Павел отмечает", "не утекают"])
                else:
                    self.assertNotIn("interview_review", result)
