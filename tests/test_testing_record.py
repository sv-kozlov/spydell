from tests.test_testing import digest
import json
from tests.test_testing_history import HistoryProject


class Record(HistoryProject):
    def setUp(self):
        super().setUp()
        check = self.plan["checks"]["Q01"]
        check.pop("binding")
        self.catalog["bindings"].pop("retry.card")
        check.update(executor="human", method="direct_ui")
        self.save()
        self.run_doc["revision"] = self.query()["revision"]
        self.run_doc["attempts"] = self.run_doc["attempts"][1:]
        self.a = self.run_doc["attempts"][0]
        self.a.update(
            actor="qa", executor="human", data_state="unknown", status="outcome_unknown"
        )
        self.trust()
        file = self.home / "policy.json"
        policy = json.loads(file.read_text())
        policy["projects"][str(self.root)]["actors"] = {
            "qa": {"executor": "human", "channels": ["cli"]}
        }
        file.write_text(json.dumps(policy))

    def submit(self, channel="cli", confirm=True):
        if confirm:
            file = self.home / "policy.json"
            policy = json.loads(file.read_text())
            policy["projects"][str(self.root)]["actors"]["qa"]["confirmation"] = digest(
                self.run_doc
            )
            file.write_text(json.dumps(policy))
        (self.root / "manual.json").write_text(json.dumps(self.run_doc))
        return self.reader.call(
            "test_record",
            dict(
                change=self.change,
                operation="record",
                build=self.build,
                revision=self.run_doc["revision"],
                path="manual.json",
            ),
            channel=channel,
        )

    def test_human_required(self):
        with self.assertRaisesRegex(ValueError, "human"):
            self.submit("mcp")
        self.assertTrue(self.submit()["trusted"])

    def test_record_conflict_fails_cli(self):
        self.submit()
        self.a["steps"][0]["observed"] = "Другой исход"
        (self.root / "manual.json").write_text(json.dumps(self.run_doc))
        result = self.cli(
            "record",
            "--revision",
            self.run_doc["revision"],
            "--build",
            self.build,
            "--path",
            "manual.json",
        )
        self.assertEqual(json.loads(result.stdout)["result"], "conflict")
        self.assertEqual(result.returncode, 1)

    def test_human_cannot_replace_interface(self):
        self.a.update(channel="api", data_state="confirmed", status="passed")
        self.a["steps"].append(
            dict(
                id="reopen",
                observed="Одна запись",
                status="passed",
                proof="artifact:read",
            )
        )
        self.assertTrue(self.submit()["trusted"])
        row = self.query("status", build=self.build)["obligations"][0]
        self.assertEqual(row["reason"], "wrong_channel")

    def test_resume_unknown(self):
        result = self.submit()
        self.assertEqual(result["first_unchecked"], "reopen")
        self.assertEqual(result["data_state"], "unknown")
        self.run_doc["run_id"] = "new"
        with self.assertRaisesRegex(ValueError, "unresolved"):
            self.submit()
        self.run_doc["previous"] = "lab-42"
        self.a.update(
            data_state="confirmed", reason="Текст виден в списке", status="passed"
        )
        self.a["steps"].append(
            dict(
                id="reopen",
                observed="Одна запись",
                status="passed",
                proof="artifact:read",
            )
        )
        self.assertEqual(self.submit()["first_unchecked"], None)

    def test_partial_step(self):
        self.a.pop("data_state")
        self.a.update(status="blocked")
        self.a["steps"][1] = dict(id="retry", status="outcome_unknown")
        self.assertFalse(self.submit(confirm=False)["trusted"])
        response = self.submit()
        self.assertEqual(response["completed"], ["save"])
        self.assertEqual(response["first_unchecked"], "retry")
        self.assertEqual(response["last_observation"], self.a["steps"][0]["observed"])
        self.run_doc["run_id"] = "new"
        with self.assertRaisesRegex(ValueError, "unresolved"):
            self.submit()

    def test_same_card(self):
        self.a["case_revision"] = "wrong"
        with self.assertRaisesRegex(ValueError, "assignment"):
            self.submit()

    def test_import_cannot_confirm_human(self):
        self.assertFalse(self.deliver()["trusted"])
