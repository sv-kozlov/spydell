"""Strict JSON for project documents, evidence and session exports."""

import json


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Повтор ключа")
    return data


def _reject(value):
    raise ValueError("invalid number")


def decode_json(raw, *, parse_float=float):
    return json.loads(
        raw, object_pairs_hook=_unique, parse_constant=_reject, parse_float=parse_float
    )


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
