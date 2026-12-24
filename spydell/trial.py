"""Opt-in local checks of Python replacements. The host supplies the trusted test contract."""

import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .formats import decode_json
from .observations import ObservationCheck, _read, _relative_path, _test_table


def _signature(node):
    # Compare syntax without line/column information, including Python 3.12 generics.
    return (ast.dump(node.args), ast.dump(node.returns) if node.returns else None,
            tuple(ast.dump(param) for param in node.type_params))


def replacement(original, answer, replace, add, *, partial=False):
    """Replace only complete functions, keeping the rest of the original in place."""
    if (not isinstance(replace, list) or not replace or not isinstance(add, list)
            or not all(isinstance(s, str) and s.isidentifier() for s in replace + add)
            or len(set(replace + add)) != len(replace + add)):
        raise ValueError("Укажите функции replace и разрешённые новые функции add")
    nodes = ast.parse(original).body
    old = {n.name: n for n in nodes if isinstance(n, ast.FunctionDef)}
    bound = {n.id for n in ast.walk(ast.Module(nodes, [])) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    bound.update(getattr(n, "name", None) for n in nodes)
    bound.update(a.asname or a.name.split(".")[0] for n in nodes if isinstance(n, (ast.Import, ast.ImportFrom))
                 for a in n.names)
    if (not set(replace) <= old.keys() or set(add) & bound
            or any(old[k].decorator_list or sum(getattr(n, 'name', None) == k for n in nodes) != 1
                   for k in replace)):
        raise ValueError("Проверьте функции в исходнике")
    parts = ast.parse(answer).body
    if not all(isinstance(n, ast.FunctionDef) and not n.decorator_list for n in parts):
        return None
    new = {n.name: n for n in parts}
    if partial:
        # The complete prefix may contain only an allowed helper.
        replace = [key for key in replace if key in new]
    if (not set(replace) <= new.keys() <= set(replace + add) or len(new) != len(parts)
            or any(_signature(new[k]) != _signature(old[k]) for k in replace)):
        return None
    # AST line numbers only count LF, CRLF and CR, even inside string literals.
    lines = io.StringIO(original, newline="").readlines()
    for k in sorted(replace, key=lambda x: old[x].lineno, reverse=True):
        node = old[k]
        lines[node.lineno-1:node.end_lineno] = [ast.get_source_segment(answer, new[k]) + "\n"]
    for k in add:
        if k in new:
            lines.append("\n\n" + ast.get_source_segment(answer, new[k]) + "\n")
    result = "".join(lines)
    compile(result, "<candidate>", "exec")
    return result


# Run only explicitly named unittest methods. Never treat a zero exit with no tests as success.
_RUN = """
import json, sys, unittest
sys.path.insert(0, '.')
results = {}
for name in sys.argv[1:]:
    suite = unittest.defaultTestLoader.loadTestsFromName(name)
    result = unittest.TestResult()
    suite.run(result)
    results[name] = ('fail' if not result.wasSuccessful() or result.expectedFailures
                     else 'skip' if result.skipped or result.testsRun != 1 else 'pass')
print(json.dumps(results))
"""


def _copy(root, folder, files):
    if not isinstance(files, list) or not files or len(files) > 1024:
        raise ValueError("Нужен список файлов для проверочной копии")
    total = 0
    hashes = {}
    for name in files:
        path = _relative_path(name)
        if name in hashes or any(p.startswith(".") for p in path.parts):
            raise ValueError("Используйте разные открытые файлы проверочной копии")
        raw = _read(root / path)
        total += len(raw)
        if total > 32_000_000:
            raise ValueError("Слишком большая проверочная копия")
        (folder / path).parent.mkdir(exist_ok=True, parents=True)
        (folder / path).write_bytes(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    return hashes


def _continuation(answer, spec, raw):
    """Only a subsequent top-level def proves the previous function ended."""
    replace, add = spec.get("replace", []), spec.get("add", [])
    if not isinstance(replace, list) or not isinstance(add, list):
        return "", []
    names = replace + add
    if not all(isinstance(n, str) and n.isidentifier() for n in names):
        return "", []
    if len(names) < 2 or len(answer.encode()) > 262144:
        return "", names
    code = re.sub(r"^```(?:python|py)?[ \t]*(?:\r\n?|\n)", "", answer.lstrip("\r\n"))
    boundary = list(re.finditer(r"(?:\A|(?<=[\r\n]))def[ \t]+", code))
    if len(boundary) < 2:
        return "", names
    prefix = code[:boundary[-1].start()]
    try:
        nodes = ast.parse(prefix).body
    except (SyntaxError, RecursionError, ValueError):
        return "", names
    saved = {n.name for n in nodes if isinstance(n, ast.FunctionDef) and not n.decorator_list}
    if len(saved) != len(nodes) or not saved < set(names):
        return "", names
    # Do not spend the only retry on a prefix that already violates the contract.
    try:
        if not replacement(raw.decode(), prefix, replace, add, partial=True):
            return "", names
    except (SyntaxError, RecursionError, ValueError):
        return "", names
    return prefix, [n for n in names if n not in saved]


def check(root, spec, answer, execute, delivery_hashes, *, previous="", truncated=False):
    if not isinstance(spec, dict) or set(spec) - {"path", "sha256", "replace", "add", "files", "test_map", "hashes"}:
        raise ValueError("Проверьте договор локальной проверки")
    path = _relative_path(spec.get("path"))
    if path.suffix != ".py":
        raise ValueError("Проверка функций поддерживает исходники Python")
    if len(answer.encode()) > 262144:
        return dict(status="wrong_scope")
    raw = _read(root / path)
    if hashlib.sha256(raw).hexdigest() != spec.get("sha256"):
        return dict(status="stale_source")
    if truncated:
        names = _continuation(answer, spec, raw)[1]
        if not names:
            raise ValueError("Проверьте список функций в договоре")
        return dict(status="length", remaining=names)
    fence = re.fullmatch(r"```(?:python|py)?[ \t]*(?:\r\n?|\n)(.*?)(?:\r\n?|\n)```", answer.strip(), re.S)
    code = fence[1] if fence else answer
    report = dict(normalized=bool(fence))
    try:
        prefix = _continuation(previous, spec, raw)[0] if previous else ""
        candidate = None
        if prefix and len((prefix + code).encode()) <= 262144:
            candidate = replacement(raw.decode(), prefix + code, spec["replace"], spec.get("add", []))
        if candidate is None:
            candidate = replacement(raw.decode(), code, spec.get("replace"), spec.get("add", []))
    except (SyntaxError, RecursionError):
        return dict(report, status="invalid_python")
    if not candidate:
        return dict(report, status="wrong_scope")
    report.update(sha256=hashlib.sha256(candidate.encode()).hexdigest())
    if not execute:
        return dict(report, status="unchecked")
    extra = spec.get("hashes", {})
    if not isinstance(extra, dict) or any(
        not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value)
        or (name in delivery_hashes and delivery_hashes[name] != value)
        for name, value in extra.items()
    ):
        raise ValueError("Проверьте отпечатки зависимостей и тестов")
    expected = delivery_hashes | extra
    mapping = spec.get("test_map")
    _test_table(mapping, {"results": {}, "exit": 0}, {})
    tests = list(dict.fromkeys(row["test"] for row in mapping.values()))
    if len(tests) > 128 or not all(t and re.fullmatch(r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*){2,}", t) for t in tests):
        raise ValueError("Нужны полные имена методов unittest")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        folder = base / "trial"
        hashes = _copy(root, folder, spec.get("files"))
        if str(path) not in hashes or hashes.keys() - expected.keys() or extra.keys() - hashes.keys():
            raise ValueError("Для исходника, тестов и зависимостей нужны файлы и отпечатки")
        if any(value != expected[name] for name, value in hashes.items()):
            return dict(report, status="stale_source")
        (folder / path).write_text(candidate, encoding="utf-8")
        try:
            run = subprocess.run([sys.executable, "-I", "-B", "-c", _RUN, *tests], cwd=folder,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 timeout=60, env={"HOME": tmp, "TMPDIR": tmp, "PATH": os.defpath})
            results = decode_json(run.stdout.splitlines()[-1].decode())
            if run.returncode or not isinstance(results, dict) or set(results) != set(tests):
                return dict(report, status="check_unavailable")
        except (IndexError, ValueError, OSError, subprocess.TimeoutExpired):
            return dict(report, status="check_unavailable")
        for name, old in hashes.items():
            current = hashlib.sha256(_read(root / name)).hexdigest()
            check_hash = hashlib.sha256(_read(folder / name)).hexdigest()
            if old != current or check_hash != (report["sha256"] if name == str(path) else old):
                return dict(report, status="stale_source")
        facts = {"exit": int("fail" in results.values()), "results": results}
        (base / "results.json").write_text(json.dumps(facts))
        observer = ObservationCheck(base, dict(source="results.json", test_map=mapping))
        status = "passed" if observer.conclusion == "match" else "test_failed"
        return dict(report, status=status, tests=observer.table,
                    facts=observer.facts()["answer"])
