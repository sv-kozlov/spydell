"""Re-read changed working files without losing revocations or missing sources."""

from spydell.core import Reader
from spydell.mcp_adapter import dispatch

if __package__:
    from .test_execution import Sandbox, write
    from .test_mcp_writes_guard import configure
else:
    from test_execution import Sandbox, write
    from test_mcp_writes_guard import configure


class Context(Sandbox):
    def setUp(self):
        super().setUp()
        self.reader = Reader(self.project)
        self.docs = self.root / "docs/.spydell/topic"
        self.paths = [
            "docs/.spydell/topic/" + x + ".md"
            for x in ["map", "rules", "third", "example"]
        ]
        for i, p in enumerate(self.paths):
            write(self.root / p, f"# Records\nRetry condition {i}\n")

    def ask(self, **args):
        return dispatch(
            self.reader,
            "ask",
            dict(
                dict(
                    question="Retry",
                    session="thread",
                    recipient="agent",
                    paths=self.paths,
                ),
                **args,
            ),
        )

    def test_working_delta(self):
        first = self.ask()
        self.assertTrue(first["complete"], first)
        write(self.root / self.paths[0], "# Records\nRetry adjusted\n")
        write(self.root / self.paths[1], "# Records\nRetry revoked\n")
        (self.root / self.paths[2]).unlink()
        delta = self.ask(previous=first["version"])
        self.assertTrue(any("adjusted" in h["text"] for h in delta["hits"]), delta)
        self.assertTrue(delta["revoked"])
        self.assertEqual({x["path"] for x in delta["unavailable"]}, {self.paths[2]})
        again = self.ask(previous=delta["version"])
        self.assertTrue(again["unavailable"])
        self.assertTrue(again["revoked"])
        self.assertFalse(
            any(
                h["path"] == self.paths[3]
                for h in again["hits"]
                if not h.get("required")
            )
        )

    def test_restore_context(self):
        first = self.ask()
        self.assertEqual(self.ask(previous=first["version"])["mode"], "delta")
        self.assertEqual(
            self.ask(previous=first["version"], recipient="other")["mode"], "full"
        )
        self.assertEqual(self.ask(previous="lost")["mode"], "full")
        configure(self.project, allow=["questions"])
        self.assertEqual(self.ask(previous=first["version"])["mode"], "full")

    def test_explicit_revocation_requires_affirmation(self):
        for phrase in (
            "Порядок не отозван.",
            "Допуск отозван не был.",
            "Допуск не отозван и по-прежнему действует.",
            "Условие НЕ было отменено.",
            "Изменения не были отозваны.",
            "Access has not been revoked.",
            "Access hasn’t been revoked.",
            "Access was never revoked.",
            "Если допуск отозван, уточни причину.",
            "Допуск отозван, если истёк срок.",
            "Access is revoked, if the permit expires.",
            "Access is revoked if the permit expires.",
            "Access may be revoked.",
            "Порядок отозван?",
        ):
            with self.subTest(phrase=phrase):
                write(self.root / self.paths[0], f"# Retry\n{phrase}\n")
                result = self.ask()
                self.assertFalse(result.get("revoked"), result)
                self.assertTrue(any(phrase in h["text"] for h in result["hits"]))

    def test_revocation_with_negated_consequence(self):
        for phrase in (
            "Допуск отозван и больше не действует.",
            "Access has been revoked and is no longer valid.",
        ):
            with self.subTest(phrase=phrase):
                write(self.root / self.paths[0], f"# Retry\n{phrase}\n")
                self.assertEqual(self.ask()["revoked"], [{"path": self.paths[0], "line": 1}])

    def test_negation_does_not_hide_another_revocation(self):
        for phrase in (
            "Порядок не отозван, но разрешение отозвано.",
            "Условие отменено.",
            "Приказ отменён.",
            "Access has not been revoked. Prior exception revoked.",
        ):
            with self.subTest(phrase=phrase):
                write(self.root / self.paths[0], f"# Retry\n{phrase}\n")
                self.assertEqual(self.ask()["revoked"], [{"path": self.paths[0], "line": 1}])

    def test_repeated_gap_and_recovery(self):
        constraint = self.paths[0]
        write(self.root / constraint, "# Retry\nНельзя изменять исходник. Порядок не отозван.\n")
        first = self.ask()
        source = self.root / self.paths[2]
        original = source.read_text()
        source.unlink()
        partial = self.ask(previous=first["version"])
        self.assertFalse(partial["unchanged"])
        repeat = self.ask(previous=partial["version"])
        self.assertTrue(repeat["unchanged"])
        self.assertFalse(repeat["complete"])
        self.assertEqual(repeat["unavailable"], [{"path": self.paths[2], "line": 1}])
        self.assertEqual([h["path"] for h in repeat["hits"]], [constraint])
        self.assertFalse(repeat.get("revoked"))
        write(source, original)
        recovered = self.ask(previous=repeat["version"])
        self.assertFalse(recovered["unchanged"])
        self.assertTrue(recovered["complete"])
        self.assertEqual(recovered["unavailable"], [])
        self.assertTrue(any(h["path"] == self.paths[2] for h in recovered["hits"]))
