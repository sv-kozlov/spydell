"""Resolve a symbol locally from one selected implementation and its test."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


def _binding(view, test):
    pairs = {(view.get("places", {}).get(str(row.get("implementation"))), check)
             for row in view.get("rows", []) for check in row.get("checks", [])
             if test is None or check == test}
    if len(pairs) != 1:
        raise ValueError("Уточните один тест и реализацию по матрице или укажите path и symbol")
    path, test = pairs.pop()
    if not isinstance(path, str) or not re.fullmatch(r"Test\w+", test):
        raise ValueError("Нужны файл реализации и имя теста Go")
    return path, test


def _declarations(code, tests, name):
    helper = Path(__file__).resolve().parent / "goast/main.go"
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "GOCACHE", "SYSTEMROOT") if k in os.environ}
    env.update(GOWORK="off", GOENV="off", GO111MODULE="off", GOTOOLCHAIN="local",
               CGO_ENABLED="0", GOPROXY="off")
    try:
        result = subprocess.run(
            ["go", "run", str(helper)], cwd=helper.parent, env=env, timeout=60,
            input=json.dumps(dict(Code=code, Test=tests, Name=name)).encode(), capture_output=True,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Не удалось запустить Go. Укажите строки исходника вручную.") from exc
    if result.returncode:
        raise ValueError("Проверьте установку Go, синтаксис исходника и наличие теста либо задайте строки")
    return json.loads(result.stdout)


def resolve(root, selection, view, read, relative, cache=None):
    if not isinstance(selection, dict):
        raise ValueError("Нужен объект excerpt")
    tests, digests, test = "", {}, ""
    if set(selection) == {"path", "symbol"}:
        path, symbol = selection["path"], selection["symbol"]
        if not isinstance(symbol, str) or not re.fullmatch(r"\w+(?:\.\w+)?", symbol):
            raise ValueError("Укажите имя функции либо тип и метод")
    elif not selection or (set(selection) == {"test"} and isinstance(selection["test"], str)):
        path, test = _binding(view or {}, selection.get("test"))
        symbol = None
    else:
        raise ValueError("Для excerpt укажите test, path и symbol либо границы с anchor")
    rel = relative(path)
    if rel.suffix != ".go" or rel.name.endswith("_test.go") or any(p.startswith(".") for p in rel.parts):
        raise ValueError("Нужен файл реализации Go внутри проекта")
    source = root / rel
    raw = read(source)
    code = raw.decode("utf-8")
    digests[source] = hashlib.sha256(raw).hexdigest()
    if test:
        target = source.with_name(source.stem + "_test.go")
        if not target.is_file():
            raise ValueError("Нет парного файла тестов. Укажите path и symbol.")
        test_bytes = read(target)
        tests = test_bytes.decode("utf-8")
        digests[target] = hashlib.sha256(test_bytes).hexdigest()
    key = (tuple(digests.items()), test)
    if cache is not None and key in cache:
        tree = cache[key]
    else:
        tree = _declarations(code, tests, test)
        if cache is not None:
            cache.clear()
            cache[key] = tree
    defs = tree["defs"]
    if symbol:
        choices = [d for d in defs if d["Symbol"] == symbol]
    else:
        def called(names):
            return [d for d in defs if d["Symbol"].split(".")[-1] in names]

        relevant = called(tree["conditions"]) or called(tree["calls"])
        choices = [d for d in relevant if test.endswith(d["Symbol"].split(".")[-1])] or relevant
    if len(choices) != 1:
        names = sorted({d["Symbol"] for d in choices or defs})
        raise ValueError("Уточните symbol. Кандидаты — " + (", ".join(names[:20]) or "нет"))
    item = choices[0]
    start, end = item["First"], item["Last"]
    lines = code.split("\n")
    anchor = lines[start - 1].strip()
    if not anchor.startswith("func ") or not lines[end - 1].strip().endswith("}"):
        raise ValueError("Нельзя выделить объявление целыми строками. Задайте границы вручную.")
    return dict(path=path, first=start, last=end, anchor=anchor), item["Symbol"], digests, raw
