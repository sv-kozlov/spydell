"""Describe the client's allowlist and exact text already in this prompt."""

import hashlib
import re
from collections import Counter
from pathlib import Path
import sys

from .context import digest
from .formats import decode_json
from .observations import _read, _relative_path


def _lines(text):
    return text.replace("\r\n", "\n").removesuffix("\n").split("\n")


def _ranges(lines, request, anchors):
    """Expand unique whole-line anchors. Never infer coverage from a path or a symbol."""
    counts = Counter(lines)
    spans = []
    for i, line in enumerate(lines):
        if (spans and i < spans[-1][1]) or counts[line] != 1 or line not in anchors:
            continue
        shift = anchors[line] - i
        first, end = i, i + 1
        while first and first + shift > 0 and lines[first - 1] == request[first + shift - 1]:
            first -= 1
        while end < len(lines) and end + shift < len(request) and lines[end] == request[end + shift]:
            end += 1
        if first == 0 and end == len(lines):
            return [[1, end]]
        while not lines[first].strip():
            first += 1
        while not lines[end - 1].strip():
            end -= 1
        # A declaration, brace or isolated common line is not a supplied excerpt.
        if sum(bool(s.strip()) for s in lines[first:end]) < 3:
            continue
        spans.append([first + 1, end])
    return spans


def inventory(root, data, assignment, hashes=None, required=None):
    if not isinstance(data, dict) or data.keys() - {"files", "request"}:
        raise ValueError("Для агента нужен объект files и необязательный request")
    names = data.get("files")
    text = data.get("request", "")
    if (not isinstance(names, list) or len(names) > 256 or not isinstance(text, str)
            or "\0" in text or len(text.encode()) > 65536):
        raise ValueError("Для агента нужны до 256 файлов и текст request до 64 КиБ")
    request = _lines(text)
    counts = Counter(request)
    anchors = {s: i for i, s in enumerate(request) if s.strip() and counts[s] == 1}
    available, provided = {}, {}
    total = 0
    for name in names:
        path = _relative_path(name)
        if not name.isprintable() or not path.name or any(p.startswith(".") for p in path.parts):
            raise ValueError("Нужен открытый относительный путь к файлу Pi")
        group = available.setdefault(path.parent.as_posix(), [])
        if path.name in group:
            raise ValueError(f"Повтор файла агента — {name}")
        group.append(path.name)
        raw = _read(root / path)
        if hashes is not None:
            hashes[name] = hashlib.sha256(raw).hexdigest()
            if required and name in required and hashes[name] != required[name]:
                # install.py relocates these manual links. Audit the actual delivered bytes.
                original = raw.replace(b"](../spydell/docs/reader.md", b"](../../docs/reader.md")
                original = original.replace(b"](../spydell/docs/testing", b"](../../docs/testing")
                if path.name != "SKILL.md" or hashlib.sha256(original).hexdigest() != required[name]:
                    raise ValueError(f"Версия {name} расходится с матрицей. Укажите --include-instructions")
                required[name] = hashes[name]
        total += len(raw)
        if total > 4_000_000 or b"\0" in raw:
            raise ValueError("Для агента нужны текстовые файлы суммарно до 4 МБ")
        source = raw.decode("utf-8")
        lines = _lines(source)
        inline = assignment.get("instructions", {}).get(name.removeprefix("skills/"))
        if source and source == inline:
            provided[name] = "full"
        elif anchors and (spans := _ranges(lines, request, anchors)):
            provided[name] = "full" if spans == [[1, len(lines)]] else spans
    return dict(available=available, provided=provided), text


def manifest(filename):
    raw = sys.stdin.buffer.read(1_000_001) if filename == "-" else _read(Path(filename).absolute())
    if len(raw) > 1_000_000:
        raise ValueError("Список файлов агента слишком велик")
    return decode_json(raw.decode("utf-8"))


def load(root, filename, assignment):
    return inventory(root, manifest(filename), assignment)


def select(root, data, view, *, binding):
    """Project the caller's allowlist. Selection cannot add access or guess a version."""
    if not isinstance(data, dict) or data.keys() - {
        "files", "request", "pin", "session", "generation", "previous"
    }:
        raise ValueError("Проверьте поля списка файлов")
    names = data.get("files", [])
    text = data.get("request", "")
    pin = data.get("pin", [])
    if (not isinstance(names, list) or not isinstance(text, str) or not isinstance(pin, list)
            or len(names) > 256 or not all(isinstance(n, str) for n in names + pin)
            or len(names) != len(set(names)) or not set(pin) <= set(names)):
        raise ValueError("Нужен список уникальных файлов и pin только из этого списка")
    for name in names:
        path = _relative_path(name)
        if not name.isprintable() or not path.name or any(p.startswith(".") for p in path.parts):
            raise ValueError("Нужны открытые относительные пути")
    session, generation = data.get("session"), data.get("generation", 0)
    if ((session is not None and (not isinstance(session, str) or not session.strip()))
            or type(generation) is not int or generation < 0):
        raise ValueError("Проверьте идентификатор сессии и номер поколения")
    # A session name can be local to a client. Never inherit unbound receipts.
    scope = digest([str(root), binding, session, generation]) if session and binding else None
    prev = data.get("previous", {})
    if not isinstance(prev, dict) or not isinstance(prev.get("loaded", {}), dict):
        raise ValueError("Ожидается квитанция предыдущего поручения")
    known = prev.get("loaded", {}) if scope and scope == prev.get("scope") else {}
    assignment = view["assignment"]
    required, paths = {}, {}
    for rel, expected in assignment["sources"].items():
        if rel in assignment.get("instructions", {}):
            continue
        hits = [n for n in names if n == rel or n.endswith("/" + rel)]
        if len(hits) != 1:
            raise ValueError(f"Недоступна однозначная инструкция {rel}. Укажите --include-instructions")
        name = hits[0]
        paths[name] = rel
        required[name] = expected
    # Match exact relative paths, including path:line and Markdown references.
    context = "\n".join([text, view["user_goal"], view.get("criterion") or "",
                         (view.get("task") or {}).get("text", ""), *view.get("places", {}).values()])
    if any(not isinstance(n, str) or len(n) > 4096 for n in names) or len(text.encode()) > 65536:
        raise ValueError("Превышен размер входа поручения")
    selected = sorted(set(required) | set(pin) | {
        n for n in names if re.search(r"(?<![\w/.-])" + re.escape(n) + r"(?![\w/-]|\.\w)", context)
    })
    hashes = {}
    files, request = inventory(root, dict(files=selected, request=text), assignment, hashes, required)
    reused = {n: h for n, h in required.items() if known.get(n) == h}
    files["omitted"] = len(names) - len(selected)
    if reused:
        files["reused"] = sorted(reused)
    receipt = dict(scope=scope, required=required, reused=reused, hashes=hashes)
    supplied = {n: h for n, h in required.items() if files["provided"].get(n) == "full"}
    if supplied:
        receipt["provided"] = supplied
    sources = assignment["sources"] | {paths[n]: h for n, h in required.items()}
    return files, request, receipt, sources
