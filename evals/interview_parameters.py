"""Offline comparison of an interview plan with the facts in a fixture."""

import json
from pathlib import Path


def examples():
    return json.loads(Path(__file__).with_name("interview-parameters.json").read_text(encoding="utf-8"))


def facts(data):
    """Compare valid plans per decision. Preserve material identity across non-adjacent groups."""
    result = {"visible_limit": data.get("visible_limit"), "breaks": [],
              "difficulty": [], "presentation": [], "material": [], "limit": []}
    labels = {}
    for group in data["groups"]:
        count = group.get("count", 1)
        if not 1 <= count <= 10000 - len(result["difficulty"]):
            raise ValueError("Invalid count")
        if group.get("break_before"):
            result["breaks"].append(len(result["difficulty"]) + 1)
        key = group.get("visual_id", data.get("visual_id"))
        material = labels.setdefault(key, len(labels)) if key is not None else None
        limits = [item["limit"] for item in (data, group) if "limit" in item]
        result["difficulty"].extend([group["difficulty"]] * count)
        result["presentation"].extend([group.get("presentation", data.get("presentation", "text"))] * count)
        result["material"].extend([material] * count)
        result["limit"].extend([min(limits, default=None)] * count)
    return result


def differences(expected, actual):
    """Use only after successful validation of the tool call."""
    left, right = facts(expected), facts(actual)
    problems = []
    if len(left["difficulty"]) != len(right["difficulty"]):
        problems.append("count")
    else:
        problems.extend(k for k in ("difficulty", "presentation", "material", "limit") if left[k] != right[k])
    problems.extend(k for k in ("breaks", "visible_limit") if left[k] != right[k])
    if set(actual) - {"groups", "limit", "visible_limit", "presentation", "visual_id"}:
        problems.append("unrequested")
    return problems


if __name__ == "__main__":
    from interview_display import tool_prompt

    for item in examples():
        print(json.dumps({"case": item["id"], "messages": tool_prompt(item["prompt"])}, ensure_ascii=False))
