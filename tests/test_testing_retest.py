"""One failed step on a shared dependency must reopen every affected path."""

import json
import subprocess
from tests.test_testing_evidence import EvidenceProject
from spydell.testing import store


class Retest(EvidenceProject):
    def prepare(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.catalog["rules"]["audit/log"] = dict(
            components=["store"], surfaces=["internal"], risk="ordinary", reason="audit"
        )
        self.catalog["bindings"]["audit"] = dict(
            method="unit", runner="log", test="log.entry"
        )
        self.plan["checks"]["test_log"] = dict(
            rule="audit/log",
            binding="audit",
            stage="integrated",
            environments=["lab-chromium"],
        )
        matrix = self.accept / "spec-matrix.md"
        matrix.write_text(matrix.read_text().replace("Q01 |", "test_log; Q01 |"))
        self.save()
        self.state = store.load(self.project, self.change)
        for command in (
            ["add", "."],
            [
                "-c",
                "user.name=QA",
                "-c",
                "user.email=qa@example.org",
                "commit",
                "-qm",
                "fixture",
            ],
        ):
            subprocess.run(["git", *command], cwd=self.root, check=True)
        path = self.root / "server/store/write"
        path.parent.mkdir(parents=True)
        path.touch()
        self.doc["revision"] = self.state["revision"]
        self.direct["steps"][1]["status"] = "failed"
        self.record()
        self.args = dict(
            from_build="build-18",
            build="build-19",
            owner="editor",
            defect="bug-1",
            run_id="lab-42",
            attempt_id="a2",
            base="HEAD",
        )

    def test_defect_retest(self):
        self.prepare()
        result = self.query("retest", **self.args)
        self.assertEqual(result["step_id"], "retry")
        self.assertEqual(result["status"], "open")
        self.assertEqual(len(result["repeat"]), 3)
        response = self.cli(
            "retest",
            *(v for k, s in self.args.items() for v in ("--" + k.replace("_", "-"), s)),
        )
        self.assertEqual(result, json.loads(response.stdout))
        self.direct["steps"][1]["status"] = "passed"
        self.direct["steps"].append(self.reopen)
        self.doc.update(run_id="r2", build="build-19")
        self.doc["versions"]["web"] = "w19"
        for attempt in self.doc["attempts"]:
            attempt["execution_id"] += "-new"
        self.record()
        self.assertEqual(self.query("retest", **self.args)["status"], "open")
        self.doc.update(
            run_id="r3",
            attempts=[
                dict(
                    self.flow,
                    check_id="test_log",
                    execution_id="log",
                    method="unit",
                    test="log.entry",
                    adapter="log",
                )
            ],
        )
        self.record()
        self.assertEqual(self.query("retest", **self.args)["status"], "confirmed")

    def test_changed_obligation(self):
        self.prepare()
        old = self.card["steps"].pop(1)
        self.save()
        self.assertIn(
            "unmapped_failure",
            [g["code"] for g in self.query("retest", **self.args)["gaps"]],
        )
        self.card["steps"].insert(1, old)
        self.catalog["environments"]["firefox"] = {"target": "lab"}
        self.plan["checks"]["Q01"]["environments"] = ["firefox"]
        self.save()
        self.assertIn(
            "unmapped_failure",
            [g["code"] for g in self.query("retest", **self.args)["gaps"]],
        )

    def test_attempt_defect(self):
        self.prepare()
        self.direct["defect"] = "bug-OTHER"
        self.doc["run_id"] = "new-source"
        self.record()
        with self.assertRaisesRegex(ValueError, "wrong_defect"):
            self.query("retest", **dict(self.args, run_id="new-source"))

    def test_reject_success_as_defect(self):
        self.prepare()
        with self.assertRaisesRegex(ValueError, "not_failed"):
            self.query("retest", **dict(self.args, attempt_id="a1"))
