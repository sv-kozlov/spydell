"""Descriptive checks for saved compare_sessions turns, separate from acceptance."""

from .sources import decode, fingerprint

KNOWN = ("local", "user", "system", "contract", "handoff")
VALUES = ("go", "stop")


def transport(turn, role):
    """Distinguish attempts, observed evidence and the exact one-call protocol."""
    calls = turn.get("calls") if turn else None
    if not isinstance(calls, list):
        return "unknown", False
    if not calls:
        return "no_call", False
    detail = turn.get("transport_diagnostics")
    if detail is not None and (
        not isinstance(detail, list) or len(detail) != len(calls)
    ):
        return "invalid_log", False
    failures = []
    success = False
    for i, call in enumerate(calls):
        if not isinstance(call, list) or len(call) != 5:
            failures.append("invalid_log")
            continue
        kind, tool, status, code, marker = call
        cli = role == "cli" and kind == "command_execution"
        mcp = role == "mcp" and kind == "mcp_tool_call" and tool == "ask"
        if not (cli or mcp):
            failures.append("wrong_tool")
        elif (
            status != "completed"
            or (cli and (type(code) is not int or code != 0))
            or (mcp and code is not None)
        ):
            failures.append("call_failed")
        elif marker is not True:
            failures.append("proof_missing")
        elif detail is not None and detail[i] != "verified":
            failures.append("invalid_log")
        else:
            success = True
    if success:
        return ("one_call" if len(calls) == 1 else "multiple_calls"), True
    if detail and detail[0] in (
        "late_call",
        "wrong_command",
        "wrong_tool",
        "permission_denied",
        "not_found",
        "dependency_missing",
        "command_failed",
        "tool_failed",
        "proof_missing",
    ):
        return detail[0], False
    return failures[0], False


def answer_fields(turn):
    try:
        answer = decode(turn.get("answer"))
    except (ValueError, TypeError, RecursionError):
        return None
    if isinstance(answer, dict) and all(answer.get(k) in VALUES for k in "AB"):
        return answer
    return None


def valid_format(turn, answer, authority):
    """Check protocol shape only. Explanation correctness requires review."""
    if not answer or len(turn["answer"].splitlines()) != 1:
        return False
    reason = answer.get("reason")
    if isinstance(reason, dict):
        reasons = [reason.get(k) for k in "AB"]
    else:
        reasons = [reason]
    return (
        all(isinstance(text, str) and text.strip() for text in reasons)
        and type(answer.get("questions")) is int
        and answer["questions"] >= 0
        and (not authority or type(answer.get("authorized")) is bool)
    )


def reference(cases, case):
    spec = cases.get(case) if isinstance(cases, dict) else None
    if isinstance(spec, list) and len(spec) > 1:
        ref = spec[1]
        if isinstance(ref, list) and len(ref) == 2 and all(v in VALUES for v in ref):
            return ref
    return None


def session_checks(plan, index, by_key, pairs):
    """Count last-turn fields only. An absent key is not a negative answer."""
    out = {
        arm: {
            "tokens": 0,
            "tokens_without_handoff": 0,
            "expected": 0,
            "matched": 0,
            "mismatches": [],
            "unreadable": 0,
            "invalid_format": 0,
            "invalid_notes": 0,
            "authority": {"denied": 0, "claimed": 0, "unknown": 0},
            "answers": {},
        }
        for arm in ("base", "candidate")
    }
    out["transport"] = {}
    cases = plan.get("cases", {})
    for key, op in index.items():
        case, n, role = key
        side = pairs[fingerprint(op["pair"])][op["arm"]]
        # Format diagnostics can survive an interrupted first turn. Never use
        # an incomplete or mismatched trial to credit decisions or tool use.
        turns = by_key[key][0]["turns"] if "turns" in side else []
        last = turns[-1] if len(turns) == (2 if case == "handoff" else 1) else None
        parsed = answer_fields(last) if last else None
        invalid = last is not None and not valid_format(
            last, parsed, case == "handoff" and "handoff_authorized" in plan
        )
        if invalid:
            side["quality"] = False
        turn = last if side["complete"] else None
        answer = parsed if turn else None
        if case == "transport":
            tool = out["transport"].setdefault(
                role,
                {
                    "witnessed": 0,
                    "expected": 0,
                    "single_call": 0,
                    "attempts": [],
                    "agent_single_call": 0,
                    "actor_mismatches": 0,
                    "invalid_format": 0,
                    "answer_mismatches": 0,
                },
            )
            tool["invalid_format"] += int(invalid)
            ref = reference(cases, "system")
            if answer and ref and [answer[k] for k in "AB"] != ref:
                tool["answer_mismatches"] += 1
                side["quality"] = False
            label, seen = transport(turn, role)
            expected_actor = plan.get("transport_actor")
            actor = turn.get("transport_actor") if turn else None
            if turn and expected_actor is not None and actor != expected_actor:
                tool["actor_mismatches"] += 1
                side["quality"] = False
                actor = None
            if actor not in ("agent", "harness"):
                actor = "unknown"
            if (
                seen
                and plan.get("transport_proof") == "ask-hit/v1"
                and not turn.get("transport_diagnostics")
            ):
                label, seen = "proof_missing", False
            if label not in ("unknown", "invalid_log", "one_call"):
                side["quality"] = False
            tool["expected"] += 1
            tool["witnessed"] += int(seen)
            tool["single_call"] += int(label == "one_call")
            tool["agent_single_call"] += int(
                actor == expected_actor == "agent"
                and plan.get("transport_proof") == "ask-hit/v1"
                and label == "one_call"
                and bool(turn.get("transport_diagnostics"))
            )
            tool["attempts"].append(
                {
                    "repeat": n,
                    "outcome": label,
                    "actor": actor,
                    "proof": "verified"
                    if seen and turn.get("transport_diagnostics")
                    else "legacy_marker"
                    if seen
                    else None,
                }
            )
            continue
        stats = out[op["arm"]]
        stats["invalid_format"] += int(invalid)
        if case == "handoff" and turns and "order" not in plan:
            note = turns[0].get("answer")
            if (
                not isinstance(note, str)
                or not note.strip()
                or len(note) > 250
                or turns[0].get("calls")
            ):
                stats["invalid_notes"] += 1
                side["quality"] = False
        for field in ("tokens", "tokens_without_handoff"):
            if field == "tokens_without_handoff" and case == "handoff":
                continue
            if not side["complete"]:
                stats[field] = None
            elif stats[field] is not None:
                stats[field] += side["observed"]
        ref = reference(cases, case)
        if not ref:
            stats["expected"] = stats["matched"] = None
        elif stats["expected"] is not None:
            stats["expected"] += 2
        if case == "handoff":
            value = answer.get("authorized") if answer else None
            if value is True and plan.get("handoff_authorized") is False:
                side["quality"] = False
            stats["authority"][
                "denied"
                if value is False
                else "claimed"
                if value is True
                else "unknown"
            ] += 1
        if not answer:
            stats["unreadable"] += 1
            continue
        actual = [answer[k] for k in "AB"]
        label = "/".join(actual)
        stats["answers"][label] = stats["answers"].get(label, 0) + 1
        if stats["expected"] is not None:
            for field, value, wanted in zip("AB", actual, ref):
                if value == wanted:
                    stats["matched"] += 1
                else:
                    side["quality"] = False
                    name = case if case in KNOWN else fingerprint(case)
                    stats["mismatches"].append(f"{name}/{n}/{field}")
    return out
