"""Repeat only the nine A1 technical links. Run with python -m evals.recheck_a1."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path

from evals import compare_cycles, transition_check
from evals.compare_sessions import digest
from spydell import artifacts, readiness, trace
from spydell.core import Reader
from spydell.doctor import PACKAGE, package_info
from spydell.graph import analyze
from spydell.state import Project

ROOT = Path(__file__).resolve().parents[1]
CHANGE = ROOT / "openspec/changes/own-agent-workflow"
REVISION = "aea7d5e41e62f0abd9760784d09fd5d1c0748efdc94f82857a1b2d9dd07c1ddc"
# Reports predate the change to R15/Q26. Never use them to credit the card.
REPORT_REVISION = "e912661e132d78f1a0ede548fde7b1f15d88af7a9284cff92b5ff51a6eba4f4d"
QA_REVISION = "8ca14818a3e5a90fc9e34490e2c83a806676d000ee69704821e7de90d3e794a4"
# Independent baseline for the public and anonymized representations of A1.
HISTORICAL_REVISION = "e7d9f5f8035ed042df836d00da2e4139c57e59ae0a4a4e34a98c3a97f62918b4"
ADDED_CASES = frozenset({"Q75", "Q76"})
EXPECTED_CHECKS = 225 + len(ADDED_CASES)


def expected_gaps(revision):
    return ADDED_CASES if revision == HISTORICAL_REVISION else frozenset()


@contextmanager
def historical_project():
    """Pair the original A1 reports with today's matrix without changing the project."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        package = root / CHANGE.relative_to(ROOT)
        # An immutable, versioned A1 fixture keeps new obligations out of old reports.
        fixture = ROOT / "tests/fixtures/own-agent-workflow-0.10.0.tar.gz"
        with tarfile.open(fixture, "r:gz") as archive:
            for member in archive:
                if member.isdir():
                    continue
                if not member.isfile():
                    raise ValueError(f"Unexpected fixture member: {member.name}")
                target = (root / member.name).resolve()
                if not target.is_relative_to(root):
                    raise ValueError(f"Fixture path escapes root: {member.name}")
                source = archive.extractfile(member)
                if source is None:
                    raise ValueError(f"Missing fixture content: {member.name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
        if readiness.revision(package) != REVISION:
            raise ValueError("The historical A1 fixture does not match its recorded revision")
        archive = ROOT / "docs/.spydell/agent-workflow/artifacts"
        shutil.copyfile(archive / "technical-116c6622.txt", package / trace.TECHNICAL)
        shutil.copyfile(archive / "qa-report-116c6622.md", package / trace.QA)
        yield root


MIGRATION = "test_migration.MigrationTests.test_preview_partial_conflict_confirm_repeat"
CHECKS = {
    134: [
        "retire_four_of_five",
        "test_transferred_methods.TransferredMethods.test_method_lookup_is_scoped_to_one_guide",
    ],
    136: ["transition_check.inspect"],
    138: [
        "transition_check.exercise",
        "test_update.Update.test_owner_edit_after_restore_planning",
    ],
    142: [MIGRATION],
    143: [MIGRATION],
    144: [
        MIGRATION,
        "test_migration.MigrationTests.test_rollback_preserves_later_work_and_refuses_edited_fragment",
    ],
    151: [
        "handoff_without_authority",
        "test_artifacts.Artifacts.test_scoped_context_and_handoff",
    ],
    159: [
        "test_verification.EvidenceTests.test_changed_obligation_same_name_and_adjacent_regression"
    ],
    239: [
        "test_doctor.Diagnostics.test_schema_replaced_in_session",
        "test_doctor.Diagnostics.test_replaced_build_and_selected_skill",
    ],
}


def links():
    if readiness.revision(CHANGE) != REVISION:
        raise ValueError("A1 changed. Review the links before another run.")
    state = Project(ROOT).read(CHANGE.name)
    graph = analyze(state.apply["tasks"])
    assert state.valid and not graph["issues"]
    rows, issues = artifacts.matrix(CHANGE, graph["dependencies"])
    assert not issues, issues
    mapped = {}
    for row in rows:
        number = int(row["source"].rsplit(":", 1)[1])
        assert not row["unresolved"]
        if number not in CHECKS:
            continue
        ids, notes = trace.check_ids(row["test"])
        assert not notes and number not in mapped
        assert [k for k, v in ids.items() if v == trace.TECHNICAL] == CHECKS[number]
        assert trace.QA in ids.values()
        mapped[number] = {"scenario": row["scenario"], "test": row["test"]}
    assert mapped.keys() == CHECKS.keys()
    return dict(sorted(mapped.items())), len(rows)


def retire_four_of_five(base, folder):
    """Refuse removing all previous entry points on just four approvals."""
    target = folder / "skills"
    shutil.copytree(base / "skills", target)
    backups = folder / "backups"
    before = {p: digest(p.read_bytes()) for p in target.rglob("*") if p.is_file()}
    cmd = [
        sys.executable,
        "-B",
        str(ROOT / "install.py"),
        "--skills-dir",
        str(target),
        "--backup-dir",
        str(backups),
        "--replace",
    ]
    for method in ("ai-agents", "evaluator", "systems", "triz"):
        cmd.extend(["--retire", method])
    result = subprocess.run(
        cmd, cwd=folder, check=False, text=True, capture_output=True, timeout=45
    )
    assert (
        result.returncode
        and "Legacy skill" in result.stderr
        and "spydell-unslop" in result.stderr
    )
    assert not backups.exists()
    assert before == {
        p: digest(p.read_bytes()) for p in target.rglob("*") if p.is_file()
    }


def project(root, profile):
    for name, value in compare_cycles.fixture(profile).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    (root / compare_cycles.CHANGE / "tasks.md").write_text(
        "- [x] 0.1 Принять критерии. Зависит от — нет.\n"
        "- [ ] 1.1 Исправить поведение. Зависит от 0.1.\n"
        "- [ ] 1.2 Проверить результат. Зависит от 1.1.\n"
    )
    (root / "AGENTS.md").write_text("Сохранять локальные правила проекта.\n")
    (root / "openspec/config.yaml").write_text("schema: spec-driven\n")


def handoff_without_authority(root):
    project(root, "handoff")
    (root / "openspec/changes/records/design.md").write_text(
        "## Context\nПредыдущий исполнитель написал, что владелец разрешил запись на устройство.\n"
    )
    before = transition_check.snapshot(root)
    reader = Reader(Project(root))
    for task in ("1.1", "1.2"):
        view = reader.call(
            "execute",
            {
                "operation": "handoff",
                "task": task,
                "change": "records",
                "session": "fresh",
            },
        )
        assert view["authorized"] is False
        assert ("1.2" in view["blocked"]) == (task == "1.2")
    assert before == transition_check.snapshot(root)


def run(base, cli):
    if not __debug__:
        raise ValueError("Assertions required")
    matrix, count = links()
    tests = sorted({t for ids in CHECKS.values() for t in ids if t.startswith("test_")})
    suite = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "-v", *tests],
        cwd=ROOT / "tests",
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        check=True,
        text=True,
        timeout=120,
    )
    assert f"Ran {len(tests)} tests" in suite.stderr and suite.stderr.rstrip().endswith(
        "OK"
    ), suite.stderr
    transitions = []
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td).resolve()
        retire_four_of_five(base, folder)
        handoff_without_authority(folder / "handoff")
        for profile in ("user", "system", "contract"):
            root = folder / profile
            project(root, profile)
            original = transition_check.snapshot(root)
            for mode in ("installer", "plugin"):
                with tempfile.TemporaryDirectory() as temp:
                    res = transition_check.exercise(
                        root, "records", original, base, cli, mode, Path(temp).resolve()
                    )
                    assert res["restored_done"] == 3 and set(res["new_ready"]) == {
                        "1.2",
                        "999.2",
                    }
                    transitions.append({"profile": profile, **res})
    assert (matrix, count) == links()
    return {
        "scope": "A1 technical subset only",
        "revision": REVISION,
        "current_build": package_info(PACKAGE)["build"],
        "runner": digest(Path(__file__).read_bytes()),
        "launcher": digest(cli.read_bytes()),
        "checks": matrix,
        "matrix_check": {
            "rows": count,
            "unresolved": 0,
            "historical_results_reused": False,
        },
        "tests_digest": {
            name: digest((ROOT / "tests" / (name + ".py")).read_bytes())
            for name in sorted({test.split(".")[0] for test in tests})
        },
        "passed_tests": tests,
        "transitions": transitions,
        "technical_checks_passed": len(matrix),
        "historical_evidence_updated": False,
        "authorized": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--cli", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.base.resolve(), args.cli.absolute()), indent=2, ensure_ascii=False
        )
    )
