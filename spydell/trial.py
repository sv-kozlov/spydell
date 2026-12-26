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
from typing import NamedTuple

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
import json, sys, traceback, unittest
from pathlib import Path
sys.path.insert(0, '.')

class Result(unittest.TestResult):
    line = None
    in_source = False
    outside_test = False

    def _exc_info_to_string(self, err, test):
        # Never return exception messages, local values or source text.
        in_test = False
        for frame, lineno in traceback.walk_tb(err[2]):
            file = Path(frame.f_code.co_filename)
            if frame.f_code.co_name == method:
                in_test = True
            if file == test_file:
                self.line = lineno
            if file == source:
                self.in_source = True
        if not in_test:
            self.outside_test = True
        return ""

results = {}
source = Path.cwd() / sys.argv[1]
for name in sys.argv[2:]:
    method = name.rsplit(".", 1)[1]
    test_file = Path.cwd().joinpath(*name.split('.')[:-2]).with_suffix('.py')
    suite = unittest.defaultTestLoader.loadTestsFromName(name)
    result = Result()
    suite.run(result)
    if result.outside_test:
        reason = "test_error"
    elif result.errors:
        reason = "source_error" if result.in_source else "test_error"
    elif result.testsRun != 1 or result.skipped:
        reason = "incomplete"
    elif result.expectedFailures or result.unexpectedSuccesses:
        reason = "expectation"
    elif result.failures:
        reason = "assertion"
    else:
        reason = "pass"
    results[name] = [reason, result.line]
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


class _StringCases(NamedTuple):
    prefix: list[str]
    selector: str | None
    cases: dict[str, tuple[str, int]]
    default: str | None


def _string_cases(fn):
    """Read the known prefix only. An opaque tail is not a default value."""
    body = iter(fn.body)
    if ast.get_docstring(fn) is not None:
        next(body)
    prefix, constants = [], set()
    node = next(body, None)
    while isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name):
                if isinstance(node.value, ast.Constant):
                    constants.add(target.id)
                else:
                    constants.discard(target.id)
        prefix.append(ast.dump(node))
        node = next(body, None)
    cases = {}
    selector = default = None
    while node:
        match node:
            case ast.If(test=test, body=[ast.Return(value=value)], orelse=tail):
                if tail:
                    body = iter(tail)
                node = next(body, None)
            case ast.Return(value=ast.IfExp(test=test, body=value, orelse=other)):
                node = ast.Return(value=other)
            case ast.Return(value=ast.Constant(value=str(result))):
                default = result
                break
            case _:
                break
        if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
            break
        match test:
            case (ast.Compare(left=ast.Name(id=name), ops=[ast.Eq()], comparators=[key])
                  | ast.Compare(left=key, ops=[ast.Eq()], comparators=[ast.Name(id=name)])):
                keys = [key]
            case ast.Compare(left=ast.Name(id=name), ops=[ast.In()], comparators=[container]) if isinstance(
                    container, (ast.List, ast.Tuple, ast.Set)):
                keys = container.elts
            case _:
                break
        if name in constants or (selector is not None and selector != name):
            break
        if not all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in keys):
            break
        selector = name
        for key in keys:
            cases.setdefault(key.value, (value.value, key.lineno))
    return _StringCases(prefix, selector, cases, default)


def _compatibility_change(original, candidate, names):
    """Flag changed explicit old cases under identical input preparation."""
    def tables(text):
        return {n.name: _string_cases(n) for n in ast.parse(text).body
                if isinstance(n, ast.FunctionDef) and n.name in names}

    before = tables(original)
    if not any(t and t.cases for t in before.values()):
        return None
    after = tables(candidate)
    for name in names:
        old, new = before[name], after[name]
        if not old or not new or old.prefix != new.prefix or new.selector not in (None, old.selector):
            continue
        changed = []
        for key, (value, line) in old.cases.items():
            result = new.cases[key][0] if key in new.cases else new.default
            if result is not None and result != value:
                changed.append(line)
        if changed:
            return dict(function=name, line=changed[0], changed=len(changed))


def check(root, spec, answer, execute, delivery_hashes, *, previous="", truncated=False):
    if not isinstance(spec, dict) or set(spec) - {"path", "sha256", "replace", "add", "files", "test_map", "hashes", "baseline"}:
        raise ValueError("Проверьте контракт локальной проверки")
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
            raise ValueError("Проверьте список функций в контракте")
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
    baseline = spec.get("baseline", {})
    if not isinstance(baseline, dict) or any(
        key not in mapping or value not in ("pass", "fail") for key, value in baseline.items()
    ):
        raise ValueError("Для baseline нужны ключи test_map и ожидаемый исход pass или fail")
    before = None
    if baseline:
        selected = {mapping[key]["test"] for key in baseline}
        if len(selected) != len(baseline):
            raise ValueError("Для разных условий baseline нужны разные тесты")
        # A preceding test may influence the failing method in the same process.
        before = _run(root, spec, path, expected, tests)
        if "status" in before:
            return dict(report, **before)
        report["baseline"] = {}
        for key, value in baseline.items():
            name = mapping[key]["test"]
            report["baseline"][key] = dict(expected=value, result=before["results"][name],
                                           reason=before["details"][name][0])
        if any(row["reason"] != ("assertion" if row["expected"] == "fail" else "pass")
               for row in report["baseline"].values()):
            return dict(report, status="baseline_mismatch")
    after = _run(root, spec, path, expected, tests, candidate)
    if "status" in after:
        return dict(report, **after)
    table = after["tests"]
    if after["verdict"] == "passed":
        change = _compatibility_change(raw.decode(), candidate, spec["replace"])
        if change:
            return dict(report, status="compatibility_change", compatibility=change,
                        tests=table, facts=after["facts"])
    elif before is None and all(reason in ("pass", "assertion", "source_error")
                                for reason, _ in after["details"].values()):
        # Compare exactly the authorised suite. No discovery or additional inputs.
        before = _run(root, spec, path, expected, tests)
        if "status" in before:
            return dict(report, **before)
    for key, row in table.items():
        if row["result"] == "pass":
            continue
        name = row["test"]
        reason, line = after["details"][name]
        row["reason"] = reason
        if key in baseline:
            row["baseline"] = baseline[key]
        elif before and before["results"][name] == "pass" and reason in ("assertion", "source_error"):
            row["baseline"] = "pass"
        filename = "/".join(name.split(".")[:-2]) + ".py"
        if filename in delivery_hashes and filename in spec["files"] and line:
            row["at"] = f"{filename}:{line}"
    return dict(report, status=after["verdict"], tests=table, facts=after["facts"])


def _run(root, spec, path, expected, tests, candidate=None):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        folder = base / "trial"
        hashes = _copy(root, folder, spec.get("files"))
        if str(path) not in hashes or hashes.keys() - expected.keys() or spec.get("hashes", {}).keys() - hashes.keys():
            raise ValueError("Для исходника, тестов и зависимостей нужны файлы и отпечатки")
        if any(value != expected[name] for name, value in hashes.items()):
            return dict(status="stale_source")
        if candidate is not None:
            (folder / path).write_text(candidate, encoding="utf-8")
        try:
            run = subprocess.run([sys.executable, "-I", "-B", "-c", _RUN, str(path), *tests], cwd=folder,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 timeout=60, env={"HOME": tmp, "TMPDIR": tmp, "PATH": os.defpath})
            details = decode_json(run.stdout.splitlines()[-1].decode())
            if (run.returncode or not isinstance(details, dict) or set(details) != set(tests)
                    or any(not isinstance(d, list) or len(d) != 2 or d[0] not in (
                        "assertion", "incomplete", "expectation", "test_error", "source_error", "pass")
                        or d[1] is not None and (type(d[1]) is not int or d[1] < 1)
                        for d in details.values())):
                return dict(status="check_unavailable")
        except (IndexError, ValueError, OSError, subprocess.TimeoutExpired):
            return dict(status="check_unavailable")
        for name, old in hashes.items():
            current = hashlib.sha256(_read(root / name)).hexdigest()
            check_hash = hashlib.sha256(_read(folder / name)).hexdigest()
            replaced = candidate is not None and name == str(path)
            if old != current or check_hash != (hashlib.sha256(candidate.encode()).hexdigest() if replaced else old):
                return dict(status="stale_source")
        results = {name: "pass" if reason == "pass" else "skip" if reason == "incomplete" else "fail"
                   for name, (reason, _) in details.items()}
        if candidate is None:
            return dict(results=results, details=details)
        facts = {"exit": int("fail" in results.values()), "results": results}
        (base / "results.json").write_text(json.dumps(facts))
        observer = ObservationCheck(base, dict(source="results.json", test_map=spec["test_map"]))
        status = "passed" if observer.conclusion == "match" else "test_failed"
        return dict(verdict=status, tests=observer.table, details=details, facts=observer.facts()["answer"])
