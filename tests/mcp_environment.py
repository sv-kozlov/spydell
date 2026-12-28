"""Private HOME and per-test MCP grants for the real stdio server."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from spydell.state import Project
from tests.test_mcp_writes_guard import configure


def mcp_environment(test, root, *allow, testing_home=None):
    """Keep runner trust separate. Reuse an existing QA history only when requested."""
    home = Path(test.enterContext(tempfile.TemporaryDirectory())).resolve()
    with patch.dict(os.environ, HOME=str(home)):
        configure(Project(root), allow)
    return {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        "PYTHONDONTWRITEBYTECODE": "1",
        "OPENSPEC_TELEMETRY": "0",
        "DO_NOT_TRACK": "1",
        "SPYDELL_TEST_HOME": str(testing_home or home),
    }
