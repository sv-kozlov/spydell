"""REQ9: observable effects of the private, local runner."""

import json
import os
from unittest.mock import patch

from spydell.testing.evidence import summarize
from spydell.testing.history import history
from tests.test_testing_permission import PermissionProject

SCRIPT = """
import json, os, sys, time
from pathlib import Path
job = json.loads(Path("assignment.json").read_text())
assert job["schema"] == "spydell.assignment/v1"
assert "UNLISTED" not in os.environ
phase = job["phase"]
with Path({trace!r}).open("a") as out:
    print(phase, *job["actions"], file=out)
if phase == "setup":
    {setup}
if phase == "cleanup":
    {cleanup}
if phase != "run":
    sys.exit(0)
checks = job["checks"]
assert [c["check_id"] for c in checks] == ["Q01", "test_retry_e2e"]
card = checks[0]
assert card["case"] == "records.retry" and card["case_revision"]
assert card["adapter"] == "browser-cases" and card["test"] == "records.retry.card"
assert not card["parameters"]
def emit(index=0, **extra):
    fact = dict(check_id=checks[index]["check_id"], status="passed",
                observed="one record", proof="lab:receipt", channel="browser")
    fact.update(extra)
    print(json.dumps(fact), flush=True)
"""
PASS = """
for step_id in card["steps"]:
    emit(step_id=step_id)
emit(execution_id="browser-1")
emit(1, execution_id="flow-2")
"""


class Runner(PermissionProject):
    def setUp(self):
        super().setUp()
        self.trace = self.root / "procedure.log"

    def adapter(self, body, setup="pass", cleanup="pass"):
        self.script.write_text(
            SCRIPT.format(trace=str(self.trace), setup=setup, cleanup=cleanup) + body
        )
        self.allow()

    def launch(self, channel="cli", **overrides):
        from spydell.testing.runner import run

        return run(self.project, dict(self.args, **overrides), channel)

    def test_configured_run(self):
        self.adapter(PASS)
        with patch.dict(os.environ, {"UNLISTED": "private"}):
            result = self.launch()
        self.assertEqual(result["state"], "completed")
        self.assertEqual(result["cleanup"], "passed")
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(
            self.trace.read_text().splitlines(),
            [
                "setup empty-author drop-ack",
                "run browser-cases web-tests",
                "cleanup reset-author",
            ],
        )
        runs = history(self.project, self.state)
        self.assertEqual(runs[0]["doc"]["run_id"], result["run_id"])
        self.assertTrue(summarize(self.state, runs, self.build)["complete"])

    def test_deny_unknown(self):
        self.adapter(PASS)
        with self.assertRaisesRegex(ValueError, "argv"):
            self.launch(argv=["script"])
        self.assertFalse(self.trace.exists())
        original = self.launch()
        (self.accept / "testing.yaml").unlink()
        replay = self.launch("mcp")
        self.assertEqual(replay["run_id"], original["run_id"])
        self.assertTrue(replay["replayed"])
        self.assertNotIn("owner", replay)
        with self.assertRaisesRegex(ValueError, "request_conflict"):
            self.launch(suite="other")
        self.assertEqual(len(self.trace.read_text().splitlines()), 3)

    def test_interrupted_attempt(self):
        self.adapter('emit(step_id=card["steps"][0])\nsys.exit(9)')
        result = self.launch()
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["command"]["exit"], 9)
        self.assertEqual(result["cleanup"], "passed")
        runs = history(self.project, self.state)
        (attempt,) = runs[0]["doc"]["attempts"]
        self.assertEqual(attempt["status"], "interrupted")
        self.assertEqual(attempt["steps"][0]["proof"], "lab:receipt")
        self.assertEqual(
            summarize(self.state, runs, self.build)["counts"]["missing"], 2
        )
        self.adapter("")
        empty = self.launch(request_id="other")
        self.assertEqual(empty["command"]["status"], "missing_results")
        self.assertEqual(empty["attempts"], 0)

    def test_resource_exclusion(self):
        self.adapter(PASS, setup="sys.exit(2)")
        setup = self.launch()
        self.assertEqual(setup["command"]["status"], "setup_failed")
        self.assertEqual(setup["cleanup"], "passed")
        self.assertEqual(
            self.trace.read_text().splitlines(),
            [
                "setup empty-author drop-ack",
                "cleanup reset-author",
            ],
        )
        self.adapter(PASS, cleanup="sys.exit(3)")
        result = self.launch(request_id="cleanup")
        self.assertEqual(result["state"], "cleanup_failed")
        self.assertEqual(result["command"]["status"], "completed")
        self.assertEqual(result["cleanup"], "failed")
        with self.assertRaisesRegex(ValueError, "resource_busy"):
            self.launch(request_id="busy")
        self.assertEqual(len(self.trace.read_text().splitlines()), 5)

    def test_only_observed_channels_and_facts_are_eligible(self):
        for index, event in enumerate(
            (
                'emit(step_id=card["steps"][0],channel="api")',
                'emit(step_id=card["steps"][-1])',
                'emit(step_id=card["steps"][0],actor="forged")',
                'emit(observed=os.environ["SPYDELL_ADAPTER_TOKEN"])',
                'print("invalid")',
            )
        ):
            with (
                self.subTest(event=event),
                patch.dict(os.environ, {"SPYDELL_ADAPTER_TOKEN": "private-token"}),
            ):
                self.profile["variables"] = ["SPYDELL_ADAPTER_TOKEN"]
                self.adapter(
                    'emit(1, effect="saved", participants=["web","api"], real=True)\n'
                    + event
                )
                result = self.launch(request_id=f"bad-{index}")
                self.assertEqual(result["command"]["status"], "invalid_output")
                self.assertEqual(result["cleanup"], "passed")
                rows = history(self.project, self.state)
                self.assertNotIn("private-token", json.dumps([rows, result]))
                (attempt,) = rows[-1]["doc"]["attempts"]
                self.assertEqual(attempt["effect"], "saved")
                self.assertEqual(attempt["participants"], ["web", "api"])
                self.assertTrue(attempt["real"])

    def test_deadline_and_output_limit_stop_the_process_group(self):
        self.profile["timeout_seconds"] = 1
        self.adapter(
            """
emit(1)
if not os.fork():
    time.sleep(1.3)
    print("late", file=open("late", "w"))
    sys.exit(0)
time.sleep(1.6)
""",
            cleanup='time.sleep(.45); assert not Path("late").exists()',
        )
        timed = self.launch()
        self.assertEqual(timed["command"]["status"], "timeout")
        self.assertEqual(timed["cleanup"], "passed")
        self.assertEqual(timed["attempts"], 1)
        self.profile["output_bytes"] = 256
        self.adapter('emit(1)\nprint("x"*10000, file=sys.stderr)')
        limited = self.launch(request_id="output")
        self.assertEqual(limited["command"]["status"], "output_limit")
        self.assertEqual(limited["attempts"], 1)

    def test_cancel_before_and_after_effect(self):
        stop = "import signal; os.kill(os.getpid(),signal.SIGINT)"
        self.adapter(PASS, setup=stop)
        before = self.launch()
        self.assertEqual(before["state"], "cancelled")
        self.assertEqual(before["attempts"], 0)
        self.assertEqual(before["cleanup"], "passed")
        self.adapter('emit(step_id=card["steps"][0])\n' + stop)
        after = self.launch(request_id="after")
        self.assertEqual(after["state"], "cancelled")
        self.assertEqual(after["cleanup"], "passed")
        self.assertEqual(after["attempts"], 1)
        self.assertTrue(self.launch(request_id="after")["replayed"])
        self.assertEqual(len(self.trace.read_text().splitlines()), 5)

    def test_in_flight_status_keeps_completed_steps(self):
        import time
        from concurrent.futures import ThreadPoolExecutor

        self.adapter('emit(step_id=card["steps"][0])\ntime.sleep(.6)')
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(self.launch)
            until = time.monotonic() + 2
            while not self.trace.exists() and time.monotonic() < until:
                time.sleep(0.01)
            while not future.done():
                status = self.launch("mcp")
                if status.get("observations"):
                    break
                time.sleep(0.01)
            self.assertEqual(status["state"], "running")
            (step,) = status["observations"][0]["steps"]
            self.assertEqual(step["proof"], "lab:receipt")
            self.assertEqual(status["run_id"], future.result()["run_id"])

    def test_revoked_after_setup_never_starts_another_process(self):
        self.adapter(PASS, setup=f"Path({str(self.home / 'policy.json')!r}).unlink()")
        result = self.launch()
        self.assertEqual(result["state"], "cleanup_failed")
        self.assertEqual(result["command"]["status"], "permission_denied")
        self.assertEqual(
            self.trace.read_text().splitlines(), ["setup empty-author drop-ack"]
        )
        self.allow()
        with self.assertRaisesRegex(ValueError, "resource_busy"):
            self.launch(request_id="other")

    def test_unused_lease_released_without_cleanup(self):
        self.adapter(PASS)
        with patch("subprocess.Popen", side_effect=OSError("unavailable")) as launch:
            result = self.launch()
            self.assertEqual(launch.call_count, 1)
        self.assertEqual(result["command"]["status"], "runner_unavailable")
        self.assertFalse(self.trace.exists())
        self.assertEqual(self.launch(request_id="other")["state"], "completed")

    def test_decoded_private_values_are_never_saved(self):
        token = 'fake"secret\\line'
        with patch.dict(os.environ, {"SPYDELL_ADAPTER_TOKEN": token}):
            self.profile["variables"] = ["SPYDELL_ADAPTER_TOKEN"]
            self.adapter('emit(1,metrics={os.environ["SPYDELL_ADAPTER_TOKEN"]:1})')
            outcome = self.launch()
            self.assertEqual(outcome["attempts"], 0)
            self.assertEqual(outcome["command"]["status"], "invalid_output")

    def test_missing_steps_and_test_failure(self):
        self.adapter('emit(execution_id="browser-1")\nemit(1, execution_id="flow-2")')
        self.assertEqual(self.launch()["command"]["status"], "missing_results")
        self.adapter('emit(1,status="failed")\nsys.exit(1)')
        result = self.launch(request_id="failed")
        self.assertEqual(result["command"]["status"], "test_failed")

    def test_replay_requires_approved_channel(self):
        self.profile["channels"] = ["cli"]
        self.adapter(PASS)
        self.launch()
        with self.assertRaisesRegex(ValueError, "channel_denied"):
            self.launch("mcp")

    def test_interruption_is_terminal(self):
        self.adapter("""
emit(step_id=card["steps"][0],proof="A:save")
emit(status="interrupted",execution_id="browser-A",reason="broken")
for step in card["steps"][1:]:
    emit(step_id=step,proof="B:step")
emit(execution_id="browser-B")
emit(1,execution_id="flow-C")
""")
        result = self.launch()
        self.assertEqual(result["command"]["status"], "invalid_output")
        runs = history(self.project, self.state)
        self.assertEqual(runs[0]["doc"]["attempts"][0]["execution_id"], "browser-A")
        self.assertFalse(summarize(self.state, runs, self.build)["complete"])
