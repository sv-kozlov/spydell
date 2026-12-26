"""Use only dbc3cfc for fixture construction, even when replaying a candidate."""

import json
import os
import shutil
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

from spydell import transaction
from spydell.identities import export
from spydell.readiness import revision
from spydell.state import Project
from spydell.testing import leases
from tests.test_execution import Sandbox, write
from tests.test_identities import IdentityTests
from tests.test_relocate import RelocateTests
from tests.test_testing_history import HistoryProject
from tests.test_testing_launch_cli import LaunchCLI
from tests.test_testing_leases import Leases
from tests.test_testing_publish import AcceptanceProject
from tests.test_testing_retest import Retest
from tests.test_testing_sync import SyncTests
from tests.test_transaction import BundleTests, TransactionTests

TYPES = {
    "A": Sandbox,
    "AB": IdentityTests,
    "A1": RelocateTests,
    "A2": TransactionTests,
    "bundle": BundleTests,
    "qa": AcceptanceProject,
    "sync": SyncTests,
    "record": HistoryProject,
    "import": HistoryProject,
    "lab": LaunchCLI,
    "defect": Retest,
    "lease": Leases,
}


def prepare(name, fixture, root):
    f = fixture
    if name == "A":
        write(
            f.tasks,
            "- [ ] 1.1 Retry. Depends on none.\n- [ ] 1.2 Metrics. Depends on 1.1.\n",
        )
        write(root / "docs/product-map.md", "# Records\nProject goal: Save once.\n")
        write(
            root / "docs/.spydell/work/map.md",
            "# Map\n| R1_Q11 | №11 | Save once. |\n\n## Открытые вопросы\n",
        )
        write(
            root / "GLOSSARY.md",
            "# Records\n## Language\n\n**Retry**: Repeat the same request.\n",
        )
        write(
            f.change / "design.md",
            '# Design\n[Retry](specs/records/spec.md#requirement-retry "spydell:req")\n',
        )
        write(
            f.change / "acceptance/spec-review.md",
            f"Independent review: pass\nReviewed revision: {revision(f.change)}\n",
        )
    elif name == "AB":
        for path, phrase in [(f.left, "Retry?"), (f.right, "Cancel?")]:
            f.generate_question(path, phrase)
        return {"left": export(Project(f.left)), "right": export(Project(f.right))}
    elif name == "A2":
        original = transaction._atomic

        def interrupt(path, *args):
            if path == f.b:
                raise InterruptedError()
            return original(path, *args)

        with (
            patch.object(transaction, "_atomic", interrupt),
            f.assertRaises(InterruptedError),
        ):
            transaction.commit(root, f.changes)
        f.assertIn("new", f.a.read_text())
        write(root / "docs/unrelated.md", "Keep this change.\n")
    elif name == "qa":
        return {"revision": f.state["revision"], "selection": json.dumps(f.selection)}
    elif name == "defect":
        f.prepare()
    elif name == "import":
        f.trust()
        write(root / "run.json", json.dumps(f.run_doc))
        return {"revision": f.run_doc["revision"]}
    elif name == "record":
        check = f.plan["checks"]["Q01"]
        check.pop("binding")
        check.update(executor="agent", method="direct_ui")
        f.catalog["bindings"].pop("retry.card")
        f.save()
        direct = f.run_doc["attempts"][1]
        direct.pop("steps")
        direct.update(
            actor="qa-agent",
            executor="agent",
            channel="browser",
            status="blocked",
            reason="lab busy",
        )
        f.run_doc.update(
            run_id="blocked", attempts=[direct], revision=f.query()["revision"]
        )
        f.trust()
        policy = f.home / "policy.json"
        data = json.loads(policy.read_text())
        data["projects"][str(root)]["actors"] = {
            "qa-agent": {"executor": "agent", "channels": ["mcp"]}
        }
        policy.write_text(json.dumps(data))
        write(root / "qa.json", json.dumps(f.run_doc))
        return {"revision": f.run_doc["revision"]}
    elif name == "lab":
        f.adapter()
        return {"revision": f.args["revision"]}
    elif name == "lease":
        first = leases.reserve(f.project, f.request, ["author"])
        lost = leases.transition(f.project, first, "outcome_unknown", "unknown")
        policy = f.home / "policy.json"
        policy.write_text(
            json.dumps({"projects": {str(root): {"reconcile": {"qa": ["mcp"]}}}})
        )
        policy.chmod(0o600)
        return {"lease": lost["lease"], "version": lost["version"]}
    return {}


@contextmanager
def project(name, source):
    with ExitStack() as stack:
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        home = tmp / "home"
        home.mkdir(mode=0o700)
        stack.enter_context(
            patch.dict(
                os.environ,
                HOME=str(home),
                SPYDELL_TEST_HOME=str(home),
                OPENSPEC_TELEMETRY="0",
                DO_NOT_TRACK="1",
            )
        )
        if name == "C":
            root = tmp / "empty"
            shutil.copytree(
                source / "openspec/schemas/spydell", root / "openspec/schemas/spydell"
            )
            write(root / "openspec/config.yaml", "schema: spydell\n")
            yield root, home, {}
            return
        f = TYPES[name]()
        stack.callback(f.doCleanups)
        f.setUp()
        root = f.left if name == "AB" else getattr(f, "fixture", f).root
        variables = prepare(name, f, root)
        yield root, Path(os.environ["SPYDELL_TEST_HOME"]), variables
