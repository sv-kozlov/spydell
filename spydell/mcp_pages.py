"""Bound continuations. A cursor selects a position, never a permission."""

import json
from hashlib import sha256


def page(items, query, scope):
    limit = min(int(query.get("limit", 5)), 20)
    cursor = query.get("cursor")
    selection = {k: v for k, v in query.items() if k != "cursor"}
    stamp = sha256(
        json.dumps([selection, scope, items], sort_keys=True).encode()
    ).hexdigest()[:24]
    offset = 0
    if cursor:
        prefix, _, position = cursor.partition(".")
        if (
            prefix != stamp
            or not position.isascii()
            or not position.isdigit()
            or len(position) > 10
        ):
            raise ValueError("stale_cursor")
        offset = int(position)
        if not 0 < offset < len(items) or offset % limit:
            raise ValueError("stale_cursor")
    end = offset + limit
    result = dict(
        items=items[offset:end],
        total=len(items),
        page_complete=end >= len(items),
        remaining=max(0, len(items) - end),
        offset=offset,
    )
    if end < len(items):
        result["cursor"] = f"{stamp}.{end}"
    return result
