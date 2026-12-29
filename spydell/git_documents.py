"""Bounded offline reads of blobs from one tree. No checkout or filters."""

import os
import re
from .state import _git


def resolve(root, ref):
    if not isinstance(ref, str) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_/.~^\-]*", ref):
        raise ValueError("Укажите ветку или коммит Git")
    return _git(root, "rev-parse", "--verify", ref+"^{commit}").strip()


def common(root, left, right):
    bases = _git(root, "merge-base", "--all", left, right, allowed=(0, 1)).splitlines()
    if len(bases) != 1:
        raise ValueError("Нет единственной общей базы Git")
    return bases[0]


def tree(root, revision, select, *paths, limit=64_000_000):
    records = _git(root, "ls-tree", "-rlz", revision, "--", *paths)
    blobs = []
    remaining = limit
    for entry in records.split("\0"):
        if not entry:
            continue
        meta, name = entry.split("\t", 1)
        if not select(name):
            continue
        mode, kind, oid, size = meta.split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"Недоступный документ Git {name}")
        remaining -= int(size)
        if remaining < 0:
            raise ValueError("Слишком большой снимок Git")
        blobs.append((name, oid, int(size)))
    data = os.fsencode(_git(root, "cat-file", "--batch",
                            data="".join(oid + "\n" for _, oid, _ in blobs).encode()))
    result = {}
    offset = 0
    for name, oid, size in blobs:
        header = f"{oid} blob {size}\n".encode()
        if not data.startswith(header, offset):
            raise ValueError("Git вернул неполный снимок")
        offset += len(header)
        result[name] = data[offset:offset+size].decode()
        offset += size + 1
    return result
