"""Connect a project snapshot to published testing results without coupling plan parsing to storage."""

from collections import defaultdict
from functools import cache

from .readiness import Analysis
from .state import Project
from .trace import RESULTS


def analysis_for(state, project=None):
    """Use both checkout roots and one publication per build within this request."""
    if project is None and getattr(state, "catalog", None):
        project = state.catalog.project
    return Analysis(state, publication=reader_for(state.directory, project))


def reader_for(directory, project=None):
    @cache
    def load(build):
        from .testing.reporting import published

        return published(
            project or Project(directory.parents[2]), directory.name, build
        )

    def publication(version, required, build, issues, details):
        try:
            summary = load(build)
        except (OSError, ValueError) as error:
            return {}, {}, [*issues, f"{RESULTS} — {error}"]
        if details is not None:
            details.update(
                {
                    key: summary[key]
                    for key in (
                        "source",
                        "counts",
                        "scenarios",
                        "reason",
                        "publication_outdated",
                        "decisions",
                        "findings",
                        "gaps",
                        "exclusions",
                        "unclosed_runs",
                    )
                }
            )
        return project_results(summary, version, required, issues)

    return publication


def project_results(summary, version, required, issues):
    """A matrix ID passes only if all of its stage and environment variants pass."""
    if summary["revision"] != version:
        issues.append(f"{RESULTS} — не подтверждена текущая редакция плана")
    if summary["reason"]:
        issues.append(f"{RESULTS} — {summary['reason']}")
    if summary["publication_outdated"]:
        issues.append(f"{RESULTS} — publication_outdated")
    for gap in summary["gaps"]:
        issues.append(f"{RESULTS} — {gap['rule']}: {gap['code']}")
    grouped = defaultdict(list)
    for row in summary["obligations"]:
        key = row["check_id"]
        grouped[key].append(row)
        if row["status"] != "passed":
            issues.append(
                f"{RESULTS} — {key} ({row['environment']}, {row['stage']})"
                f" — {row['status']}: {row['reason']}"
            )
    for key in required:
        if key not in grouped:
            issues.append(f"Нет результата {key} в {RESULTS}")
    if not summary["complete"] and not issues:
        issues.append(f"{RESULTS} — не все результаты подтверждены")
    records = {}
    order = ("failed", "blocked", "missing", "passed")
    for key, group in grouped.items():
        status = min((row["status"] for row in group), key=order.index)
        records[key] = {
            "status": status,
            "reported_status": status,
            "source": RESULTS,
            "proof": ", ".join(
                f"{row['run_id']}/{row['attempt_id']}"
                for row in group
                if "attempt_id" in row
            ),
            "variants": [
                {
                    field: row[field]
                    for field in (
                        "environment",
                        "stage",
                        "status",
                        "reason",
                        "run_id",
                        "attempt_id",
                        "step_id",
                    )
                    if field in row
                }
                for row in group
            ],
        }
    source = {key: summary[key] for key in ("revision", "build")}
    return {RESULTS: source}, records, issues


def summarize(verification, records, build):
    """Keep failures visible independently of the selected page of checks."""
    fields = ("change", "revision", "progress", "strict_valid", "evidence_complete",
              "issues", "blockers", "authorized", "blocked")
    result = {k: verification[k] for k in fields if k in verification}
    rows, failures = [], []
    for key, record in records.items():
        row = dict(id=key, status=record["status"], source=record["source"])
        rows.append(row)
        if row["status"] in ("failed", "blocked", "unknown"):
            reasons = [v["reason"] for v in record.get("variants", ())
                       if v.get("reason") and v["status"] != "passed"]
            reason = ", ".join(dict.fromkeys(reasons)) or record.get("proof") or row["status"]
            failures.append(dict(row, reason=reason[:180], detail={"operation":"report",
                "arguments":{"change":verification["change"],"build":build,"case":key}}))
    issues = verification.get("evidence_issues", [])
    result.update(build=build, failure_count=len(failures), failures=failures[:20],
                  evidence_issue_count=len(issues), evidence_issues=issues[:5],
                  omitted_failures=max(0,len(failures)-20))
    if len(issues)>5 or len(failures)>20:
        result.update(evidence_complete=False,
                      details={"operation":"report","arguments":{"change":verification["change"],"build":build}})
    return result, rows
