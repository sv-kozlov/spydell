"""Build a dialogue preview from the current handoff. No files or counters stored."""

import json
import sys

LIMIT = {"simple": 15, "medium": 7, "complex": 3}


def _first_size(topic):
    """Minimize message count, then the spread of block sizes.

    At fixed count and total, minimizing the sum of squares minimizes variance.
    Prefer the larger first block on ties. Only the displayed prefix gets IDs.
    """
    n = len(topic)
    if not n:
        return 0
    best = [(0, 0, 0)] * (n + 1)
    for start in range(n - 1, -1, -1):
        limit = max(LIMIT.values())
        options = []
        for end in range(start, min(start + limit, n)):
            limit = min(limit, LIMIT[topic[end]["difficulty"]])
            size = end - start + 1
            if size > limit:
                break
            count, squares, _ = best[end + 1]
            options.append((count + 1, squares + size * size, -size))
        best[start] = min(options)
    return -best[0][2]


def preview(last, history, pending, replies=None, delegated=False):
    """Existing numbers refer to questions already shown, never task or QA IDs."""
    existing = {item["number"]: dict(item) for item in history}
    if len(existing) != len(history) or not all(0 < n <= last for n in existing):
        raise ValueError("Сверьте историю и последний выданный номер")
    for number, answer in (replies or {}).items():
        item = existing[int(number)]
        if item.get("status", "open") not in {"open", "deferred"}:
            raise ValueError("Пересмотр принятого решения требует нового основания")
        if answer.get("status") not in {
            "answered",
            "deferred",
            "withdrawn",
        } or not answer.get("text"):
            raise ValueError("Нужен ответ или причина")
        item.update(status=answer["status"], response=answer["text"])
    choices = list(existing.values())
    by_key = {item["key"]: item for item in choices}
    if len(by_key) != len(choices):
        raise ValueError("Уточните, какие номера относятся к одному решению")
    topic = []
    seen = set()
    for request in pending:
        if request.get("fact") or (
            delegated and request.get("reversible") and not request.get("risk")
        ):
            continue
        if not all(
            existing.get(n, {}).get("status") == "answered"
            for n in request.get("requires", [])
        ):
            continue
        key = request["key"]
        if key in by_key:
            item = by_key[key]
            if item.get("status", "open") not in {
                "open",
                "deferred",
            } or not request.get("resume"):
                continue
        else:
            item = request
        if key in seen or (topic and item["topic"] != topic[0]["topic"]):
            continue
        seen.add(key)
        topic.append(item)

    shown = []
    for item in topic[:_first_size(topic)]:
        key = item["key"]
        if key not in by_key:
            last += 1
            item = dict(item, number=last, status="open")
            choices.append(item)
            by_key[key] = item
        shown.append(item)
    return {"last": last, "history": choices, "block": shown}


if __name__ == "__main__":
    print(json.dumps(preview(**json.load(sys.stdin)), ensure_ascii=False))
