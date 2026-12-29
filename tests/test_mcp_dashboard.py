"""Live dashboard discovery, access and listener lifetime through MCP."""

import json
import os
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from spydell import mcp_access
from spydell.core import Reader
from spydell.mcp_adapter import dispatch
from spydell.state import Project
from tests.mcp_baseline.candidate import SOURCE, execute, grant
from tests.mcp_baseline.replay import connect


def fetch(url, endpoint):
    with closing(HTTPConnection(urlsplit(url).netloc, timeout=3)) as client:
        client.request("GET", endpoint)
        response = client.getresponse()
        return response.status, response.read()


class DashboardCommand(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.home = base / "repo", base / "home"
        self.root.mkdir()
        self.home.mkdir()
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.reader = Reader(Project(self.root))
        (self.root / "README.md").write_text("# Test dashboard")

    def open(self, **args):
        return dispatch(self.reader, "execute", {"operation": "dashboard.open", "arguments": args})

    def test_find_and_validate_before_start(self):
        for phrase in ("dashboard", "open dashboard", "открой дашборд", "открыть дашборд"):
            found = dispatch(self.reader, "ask", {"source": "catalog", "question": phrase})
            self.assertEqual([row["operation"] for row in found["items"]], ["dashboard.open"])
            self.assertTrue(found["items"][0]["restricted"])
        with self.assertRaisesRegex(ValueError, "access_denied"):
            self.open()
        for args in ({"url": "https://example.org"}, {"port": 8000}, {"no_open": "true"}):
            with self.assertRaisesRegex(ValueError, "invalid_arguments"):
                self.open(**args)
        self.assertIsNone(self.reader.dashboard)

    def test_browser_and_revocation(self):
        grant(self.root, self.home, "dashboard.open")
        with patch("spydell.dashboard.webbrowser.open", return_value=True) as launch:
            result = self.open()
            self.addCleanup(self.reader.dashboard.close)
            self.assertTrue(result["browser_opened"])
            url = result["url"]
            launch.assert_called_once_with(url)
            self.assertEqual(fetch(url, "/")[0], 200)
            launch.side_effect = OSError("no browser")
            self.assertEqual(self.open(), {"url": url, "browser_opened": False})
        project = self.reader.project
        current = mcp_access.load(project)
        denied = mcp_access.preview(current, "deny", "matrix")
        mcp_access.save(project, current, denied, resolve_project=lambda: project)
        self.assertEqual(fetch(url, "/dashboard.json")[0], 403)
        with self.assertRaisesRegex(ValueError, "access_denied"):
            self.open(no_open=True)
        current = mcp_access.load(project)
        mcp_access.save(project, current, mcp_access.preview(current, "remove", "matrix"),
                        resolve_project=lambda: project)
        self.assertEqual(fetch(url, "/")[0], 200)
        current = mcp_access.load(project)
        mcp_access.save(project, current, mcp_access.preview(current, "deny", "dashboard.open"),
                        resolve_project=lambda: project)
        self.assertEqual(fetch(url, "/")[0], 403)

    async def test_stdio_reuses_listener_and_closes_it_on_disconnect(self):
        grant(self.root, self.home, "dashboard.open")
        async with connect(self.root, SOURCE, self.home) as (client, _):
            result = await execute(client, "dashboard.open", no_open=True)
            self.assertFalse(result["browser_opened"])
            self.assertEqual(result, await execute(client, "dashboard.open", no_open=True))
            url = result["url"]
            self.assertRegex(url, r"^http://127\.0\.0\.1:\d+/$")
            status, data = fetch(url, "/dashboard.json")
            self.assertEqual(status, 200)
            self.assertIn("project", json.loads(data))
        with self.assertRaises(ConnectionRefusedError):
            fetch(url, "/")
