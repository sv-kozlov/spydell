"""Restrictions apply before rendering, across alternate views and old links."""

from unittest.mock import patch

from spydell.core import Reader
from spydell.mcp_adapter import dispatch, RequestError

if __package__:
    from .test_execution import Sandbox
    from .test_mcp_writes_guard import configure
else:
    from test_execution import Sandbox
    from test_mcp_writes_guard import configure


class Visibility(Sandbox):
    def setUp(self):
        super().setUp()
        self.reader = Reader(self.project)
        configure(self.project, deny=["test.report", "ids.export"])

    def invoke(self, key, **args):
        return dispatch(
            self.reader,
            "execute",
            dict(operation=key, arguments=dict(change="records", **args)),
        )

    def test_build_projection_and_restore(self):
        for source in ("published", "local"):
            raw = dict(
                source=source,
                revision="v",
                build="b",
                change="records",
                markdown="SECRET",
                complete=True,
                nested=["SECRET"],
            )
            with patch.object(self.reader, "call", return_value=raw):
                self.assertEqual(
                    self.invoke("test.status", build="b", source=source),
                    dict(
                        source=source,
                        revision="v",
                        build="b",
                        change="records",
                        restricted=True,
                        state="complete",
                    ),
                )
                with self.assertRaisesRegex(RequestError, "access_denied"):
                    self.invoke("test.report", build="b", source=source)
                configure(self.project)
                self.assertEqual(
                    self.invoke("test.status", build="b", source=source), raw
                )
                configure(self.project, deny=["test.report", "ids.export"])

    def test_indirect_views_do_not_read_hidden_sources(self):
        with (
            patch.object(self.reader, "call") as call,
            patch.object(self.reader, "summary") as summary,
        ):
            for field in ("case", "selection"):
                with self.assertRaisesRegex(RequestError, "access_denied"):
                    self.invoke("test.status", build="b", **{field: "SECRET"})
            for source in ("planning", "code"):
                query = dict(question="SECRET", source=source, previous="old")
                with self.assertRaisesRegex(RequestError, "invalid_arguments"):
                    dispatch(self.reader, "ask", query)
                result = dispatch(
                    self.reader,
                    "ask",
                    dict(query, session="current", recipient="reviewer"),
                )
                self.assertTrue(result["restricted"])
                self.assertNotIn("SECRET", str(result))
            result = self.invoke("summary", build="b")
            self.assertTrue(result["restricted"])
            self.assertFalse(result["evidence_complete"])
            with self.assertRaisesRegex(RequestError, "stale_cursor"):
                self.invoke("summary", build="b", cursor="old.5")
            with self.assertRaisesRegex(RequestError, "access_denied"):
                self.invoke("report", build="b")
            call.assert_not_called()
            summary.assert_not_called()

    def test_request_status_and_error(self):
        with patch.object(
            self.reader,
            "call",
            return_value=dict(request_id="r", state="starting", lease="SECRET"),
        ):
            self.assertEqual(
                self.invoke("test.status", request_id="r"),
                dict(request_id="r", state="starting"),
            )
        with patch.object(self.reader, "call", side_effect=ValueError("SECRET")):
            with self.assertRaisesRegex(RequestError, "status_unavailable"):
                self.invoke("test.status", build="b")

    def test_revocation_before_delivery(self):
        configure(self.project)

        def revoke(*args, **kwargs):
            configure(self.project, deny=["test.report"])
            return dict(markdown="SECRET")

        with patch.object(self.reader, "call", side_effect=revoke):
            with self.assertRaisesRegex(RequestError, "access_denied"):
                self.invoke("test.status", build="b")

    def test_unrelated_permission_and_discovery(self):
        from spydell import mcp_access
        from spydell.mcp_access_cli import _effective

        configure(self.project, deny=["ids.compare"])
        self.assertIn("readiness", _effective(mcp_access.load(self.project)))
        with patch.object(self.reader, "call", return_value={"ready": True}):
            self.assertTrue(self.invoke("readiness")["ready"])
        configure(self.project, deny=["test.report"])
        self.assertNotIn(
            "test.publish_preview", _effective(mcp_access.load(self.project))
        )
        view = dispatch(
            self.reader, "ask", dict(source="catalog", operation="test.publish_preview")
        )
        self.assertTrue(view["restricted"])

    def test_real_reports(self):
        from tests.test_testing_publish import AcceptanceProject

        fixture = AcceptanceProject()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.publish(fixture.publish())
        reader = fixture.reader

        def status(source):
            return dispatch(
                reader,
                "execute",
                dict(
                    operation="test.status",
                    arguments=dict(
                        change=fixture.change, build=fixture.build, source=source
                    ),
                ),
            )

        for source in ("local", "published"):
            full = status(source)
            self.assertIn("obligations", full)
            configure(reader.project, deny=["ids.export", "test.report"])
            limited = status(source)
            self.assertEqual(
                set(limited),
                {"change", "build", "source", "revision", "restricted", "state"},
            )
            self.assertEqual(limited["source"], source)
            configure(reader.project)
            self.assertEqual(full, status(source))
