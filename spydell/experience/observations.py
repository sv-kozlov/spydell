"""Normalize local evidence. Never persist free text, raw reports or prompts."""

from collections import defaultdict

from ..trace import check_status, has_proof
from .sources import fingerprint, integer, kind, usage_counts

try:
    from ..session_cost import summarize  # included in the wheel
except ImportError:
    from evals.session_cost import summarize  # source checkout

SCHEMA = "experience/v1"
STAGES = ("inputs", "operations", "failures")
# A skill's method and the fingerprint of a series decision rule are different facts.
PROVENANCE = (
    "attempt",
    "parent",
    "run",
    "profile",
    "model",
    "build",
    "method",
    "client",
    "environment",
    "material",
    "skill",
    "declared_build",
    "series",
    "plan_digest",
    "method_digest",
    "pair",
    "arm",
    "case",
    "selection",
    "inputs",
    "position",
    "repeat",
)


def require(ok):
    if not ok:
        raise ValueError("invalid evidence")


def ident(value):
    require(isinstance(value, str) and 0 < len(value) <= 256 and value.strip() == value)
    return fingerprint(value)


def ids(values):
    require(isinstance(values, list))
    result = sorted(ident(v) for v in values)
    require(len(set(result)) == len(result))
    return result


def event(label, job, key, data, raw):
    revision = integer(raw.get("rev", 0))
    require(not revision or integer(raw.get("replaces")) == revision - 1)
    return {"kind": label, "job": job, "key": key, "rev": revision, "data": data}


def capture(root, change, task=None, case=None, section=None, build=None):
    """Call the single existing proof owner. Preserve actual selectors at invocation."""
    from ..core import Reader
    from ..state import Project

    query = {
        "operation": "report",
        "change": change,
        "task": task,
        "case": case,
        "section": section,
        "build": build,
    }
    answer = Reader(Project(root)).call(
        "execute", {k: v for k, v in query.items() if v is not None}
    )
    require(answer.get("operation") == "report")
    return bind(root, query, answer)


def bind(root, query, answer):
    scoped = dict(query, root=ident(str(root)))
    # Bind the original response by digest. Export only the fields needed for coverage.
    source = answer
    answer = {
        k: source.get(k)
        for k in (
            "operation",
            "change",
            "expected_build",
            "revision",
            "current",
            "complete",
            "evidence_complete",
            "ambiguous_matrix_lines",
            "build_mismatch",
        )
    }
    answer["digest"] = fingerprint(source)
    answer["sources"] = fingerprint(source.get("sources"))
    for name in ("issues", "evidence_issues"):
        answer[name] = [fingerprint(item) for item in source.get(name, [])]
    answer["results"] = {
        case: {
            "status": check_status(item.get("status")),
            "proof": fingerprint(item) if has_proof(item.get("proof")) else None,
        }
        for case, item in source.get("results", {}).items()
    }
    return {
        "schema": SCHEMA,
        "kind": "report",
        "query": scoped,
        "answer": answer,
        "binding": fingerprint([scoped, answer]),
    }


def report(row, root):
    answer = row.get("answer", row)
    query = row.get("query", {})
    require(isinstance(answer, dict) and isinstance(query, dict))
    keys = {"operation", "root", "change", "task", "case", "section", "build"}
    checks = answer.get("results", {})
    require(isinstance(checks, dict))
    bound = (
        set(query) == keys
        and query["root"] == ident(str(root))
        and query["operation"] == answer.get("operation") == "report"
        and query["change"] == answer.get("change")
        and query["build"] == answer.get("expected_build")
        and row.get("binding") == fingerprint([query, answer])
        and (query["case"] is None or list(checks) == [query["case"]])
    )
    scope = "unknown"
    if bound:
        scope = (
            "selected"
            if any(query[k] is not None for k in ("task", "case", "section"))
            else "full"
        )
    reason = None
    if not bound:
        if set(query) != keys:
            reason = "missing_query"
        elif query["root"] != ident(str(root)):
            reason = "different_root"
        else:
            reason = "binding_mismatch"
    lines = answer.get("ambiguous_matrix_lines") or []
    require(isinstance(lines, list) and all(type(n) is int and n > 0 for n in lines))
    # Run linkage comes from the executor, never from the act of reading.
    run = ident(row["run"]) if bound and row.get("run") else None
    data = {
        k: answer.get(k) is True for k in ("complete", "current", "evidence_complete")
    }
    data.update(
        scope=scope,
        scope_reason=reason,
        ambiguous_matrix_lines=sorted(set(lines)),
        build_mismatch=answer.get("build_mismatch") is True,
        run=run,
        selector=fingerprint(query),
        binding=fingerprint(row.get("binding")) if bound else None,
        revision=fingerprint(answer.get("revision")),
        build=fingerprint(answer.get("expected_build")),
        sources=fingerprint(answer.get("sources")),
        issues=len(answer.get("issues", [])),
        evidence_issues=len(answer.get("evidence_issues", [])),
    )
    data["checks"] = {
        ident(k): {
            "status": check_status(v.get("status")),
            "observed": has_proof(v.get("proof"))
            and check_status(v.get("status")) != "missing",
            "proof": fingerprint(v),
        }
        for k, v in checks.items()
        if isinstance(v, dict)
    }
    require(len(checks) == len(data["checks"]))
    if not answer.get("expected_build") or not answer.get("revision"):
        data["current"] = False
    if data["build_mismatch"]:
        data["current"] = False
    if (
        not data["current"]
        or not data["complete"]
        or not checks
        or data["issues"]
        or lines
        or data["evidence_issues"]
        or any(
            c["status"] != "passed" or not c["observed"]
            for c in data["checks"].values()
        )
    ):
        data["evidence_complete"] = False
    return event(
        "report", fingerprint(answer.get("change")), fingerprint(data), data, row
    )


def normalize(rows, root):
    label = kind(rows)
    out = []
    for row in rows:
        mode = row.get("kind") if label == "observations" else label
        job = ident(row.get("job", "default"))
        if mode == "compact":
            # Never initiate a read from an untrusted export.
            out.append(
                event(
                    mode,
                    ident(row["change"]),
                    fingerprint(row),
                    {
                        "revision": fingerprint(row.get("revision")),
                        "build": fingerprint(row.get("expected_build")),
                        "unchanged": row.get("mode") == "unchanged",
                    },
                    row,
                )
            )
            continue
        if mode == "run_link":
            out.append(event(mode, ident(row["binding"]), ident(row["run"]), {}, row))
            continue
        if mode == "report":
            out.append(report(row, root))
            continue
        if mode in ("codex", "claude"):
            if mode == "codex" and row.get("type") != "turn.completed":
                continue
            key = row.get("turn_id" if mode == "codex" else "session_id")
            incoming, outgoing = usage_counts(row, mode)
            data = {
                "input": incoming,
                "output": outgoing,
                "linked": bool(key),
            }
            out.append(
                event(mode, job, ident(key) if key else fingerprint(row), data, row)
            )
            continue
        if mode in ("ledger", "call"):
            key = ident(row["id"])
            data = {"id": key, "agent": ident(row["agent"]), "scoped": "job" in row}
            for field in ("input", "output", "cached"):
                if field in row:
                    data[field] = integer(row[field])
            if row.get("estimated"):
                data["estimated"] = True
            for field in PROVENANCE:
                if field in row and row[field] is not None:
                    data[field] = (
                        fingerprint(integer(row[field]))
                        if field in ("repeat", "position")
                        else ident(row[field])
                    )
            for field in ("cost_units", "duration_ms", "interventions"):
                if field in row:
                    data[field] = integer(row[field])
            if "currency" in row:
                data["currency"] = ident(row["currency"])
            out.append(event("call", job, key, data, row))
        elif mode == "outcome":
            dimension = row["dimension"]
            require(
                dimension
                in (
                    "route",
                    "execution",
                    "check",
                    "explanation",
                    "permission",
                    "action",
                )
            )
            require(row["result"] in ("pass", "fail", "unknown"))
            data = {
                "dimension": dimension,
                "run": ident(row["run"]),
                "result": row["result"],
                "evidence": ident(row["evidence"]) if row.get("evidence") else None,
            }
            if not data["evidence"]:
                data["result"] = "unknown"
            out.append(event(mode, job, ident(row["id"]), data, row))
        elif mode == "dispatch":
            out.append(event(mode, job, job, ids(row["ids"]), row))
        elif mode == "cohort":
            planned = {}
            for entry in row["jobs"]:
                j = ident(entry["job"])
                require(j not in planned)
                planned[j] = {k: ids(entry[k]) for k in STAGES}
                require(planned[j]["inputs"] and planned[j]["operations"])
            out.append(event(mode, "all", "all", planned, row))
        elif mode == "step":
            require(row["stage"] in STAGES and type(row["done"]) is bool)
            auto = row.get("assisted")
            require(auto is None or type(auto) is bool)
            data = {
                "done": row["done"],
                "assisted": auto,
                "evidenced": isinstance(row.get("evidence"), str)
                and bool(row["evidence"].strip()),
            }
            if row["stage"] == "failures":
                data["done"] &= row.get("on_time") is True
            out.append(event(row["stage"], job, ident(row["id"]), data, row))
        else:
            raise ValueError("unsupported")
    require(out)
    return out


def resolve(events):
    versions = defaultdict(lambda: defaultdict(dict))
    for e in events:
        versions[(e["kind"], e["job"], e["key"])][e["rev"]][fingerprint(e["data"])] = e[
            "data"
        ]
    active, conflicts = {}, []
    for key, chain in sorted(versions.items()):
        if max(chain) != len(chain) - 1 or any(len(v) != 1 for v in chain.values()):
            conflicts.append(key)
        else:
            active[key] = next(iter(chain[max(chain)].values()))
    return active, conflicts


def autonomy(active, conflicts):
    cohort = active.get(("cohort", "all", "all"))
    counts = {
        k: {"automatic": 0, "expected": 0, "unknown": 0, "assisted": 0, "unfinished": 0}
        for k in (*STAGES, "jobs")
    }
    if cohort is None:
        return None
    observed = defaultdict(set)
    for stage, job, key in active:
        if stage in STAGES:
            observed[stage, job].add(key)
    for stage, job, key in conflicts:
        if stage in STAGES:
            observed[stage, job].add(key)
    for job, plan in cohort.items():
        flags = set()
        for stage, keys in plan.items():
            # A newly observed incident also belongs to the recovery denominator.
            actual = observed[stage, job]
            for key in set(keys) | actual:
                step = active.get((stage, job, key))
                reasons = set()
                if not step or not step["done"]:
                    reasons.add("unfinished")
                if not step or not step["evidenced"] or step["assisted"] is None:
                    reasons.add("unknown")
                if step and step["assisted"]:
                    reasons.add("assisted")
                flags |= reasons
                counts[stage]["expected"] += 1
                for field in reasons or {"automatic"}:
                    counts[stage][field] += 1
        counts["jobs"]["expected"] += 1
        for field in flags or {"automatic"}:
            counts["jobs"][field] += 1
    for count in counts.values():
        count["ratio"] = (
            count["automatic"] / count["expected"] if count["expected"] else None
        )
    return counts


def cost(rows, expected):
    known = set(expected or [])
    matched = set(rows) & known if expected is not None else set(rows)
    missing = sorted(known - set(rows))
    foreign = sorted(set(rows) - matched)
    selected = [rows[k] for k in sorted(matched)]
    result = summarize(selected, len(known) if expected is not None else None)
    if foreign or missing:
        result["total"] = None
    result.update(
        matched=sorted(matched),
        missing=missing,
        foreign=foreign,
        expected=len(known) if expected is not None else None,
    )
    for field in ("duration_ms", "interventions", "cost_units"):
        if selected and all(field in r for r in selected):
            if field == "cost_units":
                units = {r.get("currency") for r in selected}
                if None in units or len(units) != 1:
                    continue
                result["currency"] = next(iter(units))
            result["observed"][field] = sum(r[field] for r in selected)
    result["attempts"] = (
        len({r["attempt"] for r in selected})
        if selected and all("attempt" in r for r in selected)
        else None
    )
    result["provenance"] = {
        r["id"]: {k: r.get(k) for k in PROVENANCE} for r in selected
    }
    result["unknown"] = [
        k
        for k in ("duration_ms", "interventions", "cost_units", "cached")
        if result["observed"].get(k) is None
    ]
    return result


def resolve_linked(events):
    """Establish stable job/run identities before joining revisions from multiple exports."""
    references, remaining = [], []
    for event in events:
        if event["kind"] in ("dispatch", "run_link"):
            references.append(event)
        else:
            remaining.append(event)
    refs, conflicts = resolve(references)
    links, assignments = defaultdict(set), defaultdict(set)
    for (mode, job, key), data in refs.items():
        if mode == "run_link":
            links[job].add(key)
        else:
            for call in data:
                assignments[call].add(job)
    gaps = []
    for i, item in enumerate(remaining):
        mode, key, data = item["kind"], item["key"], item["data"]
        if mode == "call":
            job = item["job"]
            if not data.get("scoped") and len(assignments[key]) == 1:
                job = next(iter(assignments[key]))
            remaining[i] = dict(
                item, job=job, data={k: v for k, v in data.items() if k != "scoped"}
            )
        elif mode == "report":
            run = data["run"]
            linked = links.get(data.get("binding"), set())
            if len(linked) > 1:
                gaps.append({"code": "ambiguous_run", "key": key})
                run = None
            elif run and linked and run not in linked:
                gaps.append({"code": "conflicting_run", "key": key})
                run = None
            elif not run and len(linked) == 1:
                run = next(iter(linked))
            if run:
                key = fingerprint([run, data["selector"]])
            remaining[i] = dict(item, key=key, data=dict(data, run=run))
    active, other_conflicts = resolve(remaining)
    return refs | active, conflicts + other_conflicts, gaps, assignments


def summary(events):
    active, conflicts, gaps, owners = resolve_linked(events)
    gaps.extend({"code": "conflict", "key": list(key)} for key in conflicts)
    calls, sent, reports, aggregate = defaultdict(dict), {}, [], []
    proofs = defaultdict(set)
    outcomes = []
    for (mode, job, key), data in active.items():
        if mode == "call":
            owners[key].add(job)
            calls[job][key] = data
        elif mode == "dispatch":
            sent[job] = data
        elif mode in ("claude", "codex"):
            aggregate.append(dict(data, source=mode, job=job, key=key))
            if not data["linked"]:
                gaps.append({"code": "unlinked_aggregate", "key": key})
        elif mode == "outcome":
            outcomes.append(dict(job=job, key=key, **data))
        elif mode == "compact":
            gaps.append({"code": "report_required", "key": key})
        elif mode == "report":
            reports.append(data)
            if not data["evidence_complete"]:
                gaps.append({"code": "proof_incomplete", "key": key})
            if data["scope"] == "unknown" or not data["run"]:
                gaps.append({"code": "report_origin_unknown", "key": key})
            elif not data["current"] or not data["complete"]:
                gaps.append({"code": "report_not_current_or_complete", "key": key})
            else:
                for case, check in data["checks"].items():
                    if check["observed"]:
                        proofs[(job, data["run"], case)].add(
                            (data["build"], check["proof"])
                        )
    ambiguous = set()
    for call, claimants in owners.items():
        if len(claimants) > 1:
            ambiguous.update(claimants)
            gaps.append({"code": "call_owner_conflict", "key": call})
    jobs = {}
    for job in sorted(calls.keys() | sent.keys()):
        result = cost(calls[job], sent.get(job))
        if job in ambiguous or any(
            c[1] == job and c[0] in ("call", "dispatch") for c in conflicts
        ):
            result["total"] = None
        if result["total"] is None:
            gaps.append({"code": "ledger_incomplete", "key": job})
        jobs[job] = result
    if any(len(v) > 1 for v in proofs.values()):
        gaps.append({"code": "conflicting_proof", "key": "checks"})
    return {
        "jobs": jobs,
        "outcomes": outcomes,
        "reports": reports,
        "observed_checks": sum(len(v) == 1 for v in proofs.values()),
        "aggregates": aggregate,
        "autonomy": autonomy(active, conflicts),
        "gaps": gaps,
        "unique": len(active),
        "conflicts": len(conflicts),
    }
