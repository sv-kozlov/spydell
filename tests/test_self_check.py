import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from spydell.codex import Harness
from spydell.self_check import SelfCheck
from spydell import assignments


class SavedChange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "sample.py"
        self.source.write_text("value = 0")
        self.request = dict(files=["sample.py"], command=["python3", "-B", "test.py"])
        self.rpc = Mock()
        self.rpc.request.return_value = {"exitCode": 0, "stdout": "OK", "stderr": ""}

    def check(self):
        return SelfCheck(self.root, self.request)

    def test_check_request(self):
        (self.root / "link").symlink_to(self.source)
        for files in ([], [""], ["."], ["/etc/passwd"], ["../other"], ["link"],
                      ["./sample.py"], ["sample.py"] * 2, [".git/config"], [1]):
            with self.subTest(files=files), self.assertRaises(ValueError):
                SelfCheck(self.root, self.request | dict(files=files))
        for command in ([], "ls", [""], [1], ["test\x00"]):
            with self.assertRaises(ValueError):
                SelfCheck(self.root, self.request | dict(command=command))
        with self.assertRaises(ValueError):
            SelfCheck(self.root, self.request | dict(cwd="/"))

    def test_check_scope(self):
        job = self.check()
        self.assertIn("missing_change", job.run(self.rpc)["issues"])
        self.source.write_text("value = 1")
        cache = self.root / "__pycache__"
        cache.mkdir()
        (cache / "sample.pyc").write_bytes(b"cache")
        result = job.run(self.rpc)
        self.assertIn("__pycache__/sample.pyc", result["unexpected"])
        self.assertEqual(result["status"], "failed")
        self.assertTrue(cache.exists())
        self.rpc.request.assert_not_called()
        job = self.check()
        self.source.unlink()
        self.source.symlink_to(cache / "sample.pyc")
        self.assertNotEqual(job.run(self.rpc)["status"], "passed")
        self.rpc.request.assert_not_called()

    def test_check_execution(self):
        job = self.check()
        self.source.write_text("value = 1")
        result = job.run(self.rpc)
        self.assertEqual(result["status"], "passed")
        self.rpc.request.assert_called_once()
        method, params = self.rpc.request.call_args.args
        self.assertEqual(method, "command/exec")
        self.assertEqual(params["sandboxPolicy"], {"type": "readOnly", "networkAccess": False})
        self.assertEqual(params["env"]["PYTHONDONTWRITEBYTECODE"], "1")
        self.assertEqual(params["command"], self.request["command"])
        for code in (1, None, False):
            self.rpc.request.return_value = dict(exitCode=code)
            self.assertEqual(job.run(self.rpc)["status"], "failed")
        self.rpc.request.side_effect = ValueError("unavailable")
        self.assertEqual(job.run(self.rpc)["status"], "failed")

        def mutate(*args):
            self.source.write_text("value = 2")
            return dict(exitCode=0)

        self.rpc.request.side_effect = mutate
        self.assertIn("changed_during_check", job.run(self.rpc)["issues"])

    def test_checked_turn(self):
        reader = Mock()
        reader.project.root = self.root
        view = dict(strict_valid=True, candidates=["1.1"], complete=True, mode="full", version="v1",
                    assignment=assignments.prepare("implement", ["user"], "Task", [], True))
        reader.prepare_write.return_value = view, Mock()
        opts = dict(operation="handoff", change="demo", task="1.1", action="implement",
                    goal="Fix", self_check=self.request)
        with self.assertRaises(ValueError):
            Harness(self.rpc, "t").turn(reader, opts)
        self.rpc.request.assert_not_called()
        client = Harness(self.rpc, "t", writable=True)
        client._finish = Mock(return_value=dict(answer="done", compacted=False, rereads=[]))
        self.rpc.request.side_effect = [{}, {"turn": {"id": "a"}}]
        result = client.turn(reader, opts)
        self.assertTrue(result["delivery_ok"])
        self.assertEqual(result["self_check"]["status"], "failed")
        prompt = self.rpc.request.call_args.args[1]["input"][0]["text"]
        self.assertIn("sample.py", prompt)
        self.assertNotIn("test.py", prompt)
