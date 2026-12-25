import json
from tests.test_testing_history import HistoryProject
from spydell.testing.history import save


class AcceptanceProject(HistoryProject):
    def setUp(self):
        super().setUp()
        self.project = self.reader.project
        self.state = self.query()
        self.file = self.accept / "results.json"
        flow, card = self.run_doc["attempts"]
        flow.update(adapter="web-tests", test="records.retry.e2e")
        card.update(
            adapter="browser-cases", test="records.retry.card", channel="browser"
        )
        card["steps"].append(
            dict(
                id="reopen",
                status="passed",
                observed="Одна запись",
                proof="artifact:last",
            )
        )
        self.run_doc["command"]["private"] = "private-raw-log"
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.selection = [
            dict(
                check_id=a["check_id"],
                stage=a["stage"],
                environment=a["environment"],
                run_id=self.run_doc["run_id"],
                attempt_id=a["attempt_id"],
                reason="Приёмка",
            )
            for a in self.run_doc["attempts"]
        ]

    def publish(self, preview=None):
        data = dict(
            change=self.change,
            build=self.build,
            operation="publish",
            revision=self.state["revision"],
            selection=json.dumps(self.selection),
        )
        if preview:
            return self.reader.call(
                "test_record", dict(data, expected=preview["expected"])
            )
        return self.reader.call("test_query", data)


class Publish(AcceptanceProject):
    def test_preview_commit(self):
        preview = self.publish()
        self.assertFalse(self.file.exists())
        self.assertNotIn("private-raw", str(preview))
        self.publish(preview)
        doc = json.loads(self.file.read_text())
        self.assertEqual(self.state["revision"], self.query()["revision"])
        self.assertEqual(len(doc["cases"]), 1)
        self.assertNotIn("private-raw", self.file.read_text())
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.publish(preview)

    def test_late_import(self):
        preview = self.publish()
        self.run_doc["attempts"][0]["status"] = "failed"
        save(self.project, self.state, self.run_doc, "another", trusted=True)
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.publish(preview)
        self.assertFalse(self.file.exists())

    def test_partial_selection_rejected(self):
        self.selection.pop()
        with self.assertRaisesRegex(ValueError, "selection"):
            self.publish()

    def test_private_details(self):
        from spydell.testing.publication import cleaned

        attempt = self.run_doc["attempts"][1]
        attempt.update(
            effect={"raw": "private-field"},
            metrics={"raw": "private-field"},
            provider_state="private-field",
        )
        attempt["steps"][0]["proof"] = "   "
        output = cleaned(dict(doc=self.run_doc, trusted=True, trusted_sources=[]))
        self.assertNotIn("private-field", str(output))
        self.assertFalse(
            output["doc"]["attempts"][1]["steps"][0].get("proof", "").strip()
        )

    def test_only_public_shapes(self):
        from spydell.testing.publication import cleaned

        doc = self.run_doc
        doc["previous"] = "prior"
        run = dict(doc=doc, trusted=True, trusted_sources=[])
        self.assertEqual(cleaned(run)["doc"]["previous"], "prior")
        for obj, key in [
            (doc["versions"], "api"),
            (doc["command"], "exit"),
            (doc["attempts"][0], "real"),
            (doc["attempts"][1], "channel"),
        ]:
            old = obj.get(key)
            obj[key] = {"raw": "private-field"}
            with self.assertRaises(ValueError):
                cleaned(run)
            if old is None:
                obj.pop(key)
            else:
                obj[key] = old

    def test_interruption_without_channel_blocks_publication_of_old_success(self):
        lost = self.run_doc["attempts"][1]
        self.run_doc.update(run_id="missing-channel", attempts=[lost])
        lost.update(
            execution_id="lost", status="outcome_unknown", steps=lost["steps"][:1]
        )
        lost.pop("channel")
        self.trust()
        self.assertTrue(self.deliver()["trusted"])
        self.assertFalse(self.query("status", build=self.build)["complete"])
        self.publish(self.publish())
        self.assertFalse(self.query("report", build=self.build)["complete"])

    def test_unknown_overrides_selected_success_until_confirmed(self):
        lost = self.run_doc["attempts"][1]
        lost["data_state"] = "unknown"
        self.run_doc.update(run_id="lost", attempts=[lost])
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        status = self.query("status", build=self.build)
        self.assertFalse(status["complete"])
        self.assertEqual(status["pending"][0]["reason"], "outcome_unknown")
        self.publish(self.publish())
        self.assertFalse(self.query("report", build=self.build)["complete"])
        lost.update(data_state="confirmed", reason="one record")
        self.run_doc.update(run_id="checked", previous="lost")
        save(self.project, self.state, self.run_doc, "lab", trusted=True)
        self.assertTrue(self.query("status", build=self.build)["complete"])
        self.publish(self.publish())
        self.assertTrue(self.query("report", build=self.build)["complete"])
