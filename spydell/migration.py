"""Local V7 migration. Scanning never follows links or changes an installation."""

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import uuid


METHODS = {
    "triz": "провести анализ по ТРИЗ",
    "systems": "провести системный анализ",
    "ai-agents": "спроектировать агентную систему",
    "evaluator": "оценить полезность",
    "unslop": "отредактировать текст",
}
LEGACY = re.compile(
    r"(?<![\w-])(?:[$/])?(?:spydell:)?spydell-("
    + "|".join(METHODS)
    + r")(?![\w-])(?:/(?:SKILL\.md|references/[\w./-]+\.md))?",
    re.I,
)
HISTORY = re.compile(
    r"^(?:история(?: изменений| выпусков| выпуска| версий)?|что изменилось|changelog|release notes|history)$",
    re.I,
)
GENERATED = set(
    """
.git .hg .svn .cache .next .nuxt .venv .venv-reader venv __pycache__ .pytest_cache
node_modules vendor .gradle .idea .build .tox .mypy_cache .ruff_cache .turbo
dist build target out coverage deriveddata .terraform .yarn .pnpm-store
""".split()
)
SECRET = re.compile(
    r"(?:^|[-_.])(secrets?|credentials?|passwords?|passwd|private|api[-_]?key|id_rsa|env|"
    r"tokens?|keychain|kubeconfig|aws|ssh|gnupg|npmrc|netrc|pem|p12|pfx|key)(?:$|[-_.])",
    re.I,
)
PROSE = {".md", ".mdx", ".txt", ".rst", ".adoc", ".mdc"}
TEXT = PROSE | set(
    """
.json .jsonc .toml .ini .yaml .yml .xml .conf .cfg .properties .sh .bash .zsh .fish
.py .rb .go .pl .js .jsx .ts .tsx .cjs .mjs .rs .lua .ps1 .bat .cmd .mk .gradle
.kt .swift .java .php .c .cpp .h .cs .html .vue .prompt .rules .cfg .example
""".split()
)
LIMIT = 2 * 1024 * 1024


def _absolute(path):
    path = Path(path).expanduser().absolute()
    if sys.platform == "darwin" and path.parts[1:2] in {("var",), ("tmp",)}:
        # macOS exposes temporary projects under both /var and /private/var.
        path = Path("/private", *path.parts[1:])
    if ".." in path.parts:
        raise ValueError("Укажите прямой путь без ..")
    return path


@contextmanager
def _directory(path):
    """Pin each directory, including the root, without traversing symbolic links."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for name in path.parts[1:]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _read(fd, name):
    with open(
        name,
        "rb",
        opener=lambda n, flags: os.open(
            n, flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd
        ),
    ) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("special-or-hardlink")
        data = stream.read(4096)
        if b"\0" in data:
            raise ValueError("binary")
        data += stream.read(LIMIT + 1 - len(data))
        if len(data) > LIMIT:
            raise ValueError("oversize")
        if b"\0" in data:
            raise ValueError("binary")
        return data.decode("utf-8"), info


def _id(*items):
    return hashlib.sha256(json.dumps(items, ensure_ascii=True).encode()).hexdigest()[
        :24
    ]


def _find(root, path, text):
    if "spydell-" not in text.lower():
        return
    prose = path.suffix.lower() in PROSE
    archived = prose and (
        bool(
            {"archive", "archives", "архив", "history"}
            & set(path.as_posix().lower().split("/"))
        )
        or path.stem.lower() in {"changelog", "history", "release-notes", "changes"}
    )
    context = set(path.as_posix().lower().split("/"))
    reference = bool(
        context & {"evals", "tests", "fixtures", "research", "acceptance"}
    ) or (
        path.stem.lower() in {"map", "critique", "progress"}
        or {"openspec", "changes"} <= context
    )
    section = 0
    fence = None
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        if line.lstrip().startswith(("```", "~~~")):
            marker = line.lstrip()[:3]
            fence = None if fence == marker else fence or marker
        if not fence and (heading := re.match(r"^(#{1,6})\s+(.+)", line)):
            level = len(heading[1])
            if not section or level <= section:
                section = level if HISTORY.fullmatch(heading[2].strip()) else 0
        for match in LEGACY.finditer(line):
            old = match[0]
            method = match[1].lower()
            guide = f"spydell/references/methods/{method}/guide.md"
            tail = old.lstrip("$/").split("/", 1)
            prefix = line[: match.start()]
            suffix = line[match.end() :]
            replacement = None
            if archived or (prose and section):
                kind = "history"
            elif reference:
                kind = "ambiguous"
            elif (
                not prose
                or fence
                or re.search(
                    r"\b(?:run|exec|command|codex|claude)\s*[:= ]\s*$", prefix, re.I
                )
            ):
                kind = "automation"
            elif (
                suffix.startswith(("/", "#", "\\", "?"))
                or "://" in prefix.split(" ")[-1]
            ):
                kind = "ambiguous"
            elif len(tail) == 2 and (
                ":" in tail[0] or old.startswith("$") or re.match(r"[.\w-]", suffix)
            ):
                kind = "ambiguous"
            elif len(tail) == 2:
                kind = "path"
                dest = "guide.md" if tail[1] == "SKILL.md" else tail[1]
                if ".." in dest.split("/") or not (
                    dest.startswith("references/") or dest == "guide.md"
                ):
                    kind = "ambiguous"
                else:
                    replacement = (
                        "/" if old.startswith("/") else ""
                    ) + f"spydell/references/methods/{method}/{dest}"
            elif (
                prefix.endswith(("/", "\\", "(", "[", "@"))
                or suffix.startswith("](")
                or (
                    "`" in prefix
                    and re.search(r"\b(?:run|exec|codex|claude)\b", prefix, re.I)
                )
                or (
                    path.name.upper()
                    not in {"AGENTS.MD", "CLAUDE.MD", "GEMINI.MD", "SKILL.MD"}
                    and not old.startswith(("$", "/", "spydell:"))
                    and not re.search(
                        r"(?:вызов|вызва|запуст|использ|invoke|use|call)", prefix, re.I
                    )
                )
            ):
                kind = "ambiguous"
            else:
                kind = "call"
                replacement = "Попроси spydell " + METHODS[method]
            ident = _id(root, str(path), number, match.start(), line, kind, replacement)
            yield dict(
                root=root,
                path=str(path),
                line=number,
                column=match.start() + 1,
                kind=kind,
                old=old,
                replacement=replacement,
                method=guide,
                id=ident,
            )


def _walk(root, fd, path, report, skipped, excluded):
    def gap(item, reason):
        report["gaps"].append(dict(root=root, path=str(item), reason=reason))

    for name in sorted(os.listdir(fd)):
        child = path / name
        if excluded and str(Path(root) / child).casefold() in excluded:
            skipped["unselected-consumer"] += 1
            continue
        lower = name.lower()
        if (
            lower in GENERATED
            or lower.endswith((".min.js", ".min.css", ".lock", ".generated.ts"))
            or lower in {"package-lock.json", "pnpm-lock.yaml", "npm-shrinkwrap.json"}
        ):
            skipped["generated"] += 1
            continue
        if SECRET.search(name):
            skipped["sensitive"] += 1
            continue
        try:
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                gap(child, "symlink")
            elif stat.S_ISDIR(info.st_mode):
                sub = os.open(
                    name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd
                )
                try:
                    _walk(root, sub, child, report, skipped, excluded)
                finally:
                    os.close(sub)
            elif (
                child.suffix
                and child.suffix.lower() not in TEXT
                or not child.suffix
                and lower
                not in {
                    "makefile",
                    "dockerfile",
                    "jenkinsfile",
                    "justfile",
                    "taskfile",
                    ".cursorrules",
                    ".clinerules",
                    ".windsurfrules",
                    ".bashrc",
                    ".zshrc",
                    "readme",
                }
                and not info.st_mode & 0o111
            ):
                skipped["other-format"] += 1
            elif not stat.S_ISREG(info.st_mode):
                gap(child, "special")
            elif info.st_size > LIMIT:
                gap(child, "oversize")
            else:
                text, _ = _read(fd, name)
                report["checked"][root] += 1
                report["findings"].extend(_find(root, child, text))
        except UnicodeDecodeError:
            gap(child, "encoding")
        except (OSError, RecursionError) as error:
            gap(child, type(error).__name__)
        except ValueError as error:
            if str(error) == "binary" and not child.suffix:
                skipped["binary"] += 1
            else:
                gap(child, str(error))


def scan(
    roots,
    *,
    consumers=(),
    coverage_confirmed=False,
    isolated=False,
    isolation_verified=False,
):
    """Consumers are declarations only. Never access a consumer outside roots."""
    selected = list(dict.fromkeys(str(_absolute(root)) for root in roots))
    known = {str(_absolute(item)) for item in consumers}
    if not selected:
        raise ValueError("Не задана область проверки")
    unchecked = sorted(known.difference(selected))
    excluded = {item.casefold() for item in unchecked}
    blockers = []
    report = dict(
        roots=selected,
        checked=dict.fromkeys(selected, 0),
        findings=[],
        gaps=[],
        skipped={},
        unchecked_consumers=unchecked,
        blockers=blockers,
    )
    if isolated:
        if not isolation_verified:
            blockers.append("isolation-unverified")
    else:
        if not coverage_confirmed or not known:
            blockers.append("coverage-unknown")
        if unchecked:
            blockers.append("unchecked-consumers")
    for root in selected:
        skipped = Counter()
        try:
            with _directory(Path(root)) as fd:
                _walk(root, fd, Path(), report, skipped, excluded)
        except (OSError, RecursionError) as error:
            report["gaps"].append(
                dict(root=root, path=".", reason=type(error).__name__)
            )
        report["skipped"][root] = dict(skipped)
    if report["gaps"]:
        blockers.append("incomplete-scan")
    if any(item["kind"] != "history" for item in report["findings"]):
        blockers.append("legacy-dependencies")
    report["ready"] = not blockers
    return report


def _edit(root, path, text, approved):
    """Recreate changes from the current input. A previous report is never a write plan."""
    edits = [row for row in _find(root, path, text) if row["id"] in approved]
    if (
        not edits
        or {e["id"] for e in edits} != set(approved)
        or any(not e["replacement"] for e in edits)
    ):
        raise ValueError(f"Фрагмент изменился или требует ручной проверки: {path}")
    lines = text.splitlines(keepends=True)
    for row in reversed(edits):
        i, j = row["line"] - 1, row["column"] - 1
        lines[i] = lines[i][:j] + row["replacement"] + lines[i][j + len(row["old"]) :]
    return "".join(lines)


def _undo(before, after, current, path):
    if current == after or current == before:
        return before
    lines = current.splitlines(keepends=True)
    installed_lines = after.splitlines()
    occurrences = Counter(installed_lines)
    positions = defaultdict(list)
    current_lines = current.splitlines()
    for i, line in enumerate(current_lines):
        positions[line].append(i)
    changes = {}

    def context(rows, end):
        headings = {}
        fence = None
        for line in rows[:end]:
            if line.lstrip().startswith(("```", "~~~")):
                marker = line.lstrip()[:3]
                fence = None if fence == marker else fence or marker
            if not fence and (header := re.match(r"^(#{1,6})\s+(.+)", line)):
                level = len(header[1])
                headings = {i: text for i, text in headings.items() if i < level}
                headings[level] = header[2]
        return headings, fence

    for pos, (previous, installed) in enumerate(
        zip(before.splitlines(), installed_lines, strict=True)
    ):
        if previous == installed:
            continue
        hits = positions[installed]
        if len(hits) != 1 or hits[0] in changes or occurrences[installed] != 1:
            raise ValueError(f"Конфликт при откате: {path}")
        location = hits[0]
        if location != pos:
            # A unique string can also be a new example in the same section.
            # Only follow shifted blocks with a surviving adjacent anchor.
            def anchor(line):
                return re.sub(r"^(\s*[-+*]\s+)\[[ xX]\]", r"\1[ ]", line)

            original_anchors = Counter(map(anchor, installed_lines))
            current_anchors = Counter(map(anchor, current_lines))
            if not any(
                0 <= pos + d < len(installed_lines)
                and 0 <= location + d < len(current_lines)
                and installed_lines[pos + d].strip()
                and anchor(installed_lines[pos + d])
                == anchor(current_lines[location + d])
                and original_anchors[anchor(installed_lines[pos + d])] == 1
                and current_anchors[anchor(current_lines[location + d])] == 1
                for d in (-1, 1)
            ):
                raise ValueError(f"Конфликт при откате: {path}")
        if context(installed_lines, pos) != context(current_lines, location):
            raise ValueError(f"Изменилась область замены: {path}")
        changes[hits[0]] = installed, previous
    for i, (installed, previous) in changes.items():
        lines[i] = previous + lines[i][len(installed) :]
    return "".join(lines)


def _write(fd, name, data, mode):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "wb") as stream:
        stream.write(data.encode("utf-8"))
        stream.flush()
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())


def _replace(target, before, after, info):
    from . import storage

    with _directory(target.parent) as fd:
        temporary = ".spydell-" + uuid.uuid4().hex
        _write(fd, temporary, after, info.st_mode & 0o777)
        cleanup = True
        try:
            current, actual = _read(fd, target.name)
            if (
                current != before
                or not os.path.samestat(info, actual)
                or info.st_mode != actual.st_mode
            ):
                raise ValueError(f"Конфликт при записи: {target}")
            cleanup = False
            storage._exchange(temporary, target.name, dir_fd=fd)
            os.fsync(fd)
            displaced, previous = _read(fd, temporary)
            if (displaced != before or not os.path.samestat(info, previous)
                    or previous.st_mode != info.st_mode):
                raise ValueError(f"Конфликт при записи {target}. Сохранена версия {target.parent / temporary}")
            cleanup = True
            if _read(fd, target.name)[0] != after:
                raise ValueError(f"Не подтверждена запись: {target}")
        finally:
            if cleanup:
                try:
                    os.unlink(temporary, dir_fd=fd)
                except FileNotFoundError:
                    pass


def _change(roots, backup, groups=None, *, excluded=()):
    """One private journal per operation, written before the first replacement."""
    if any(
        Path(one).is_relative_to(other)
        for one in roots
        for other in roots
        if one != other
    ):
        raise ValueError("Для записи выберите непересекающиеся корни")
    backup = _absolute(backup)
    if any(
        backup.is_relative_to(root) or Path(root).is_relative_to(backup)
        for root in roots
    ):
        raise ValueError("Копия должна быть вне проектов")
    rollback = groups is None
    if rollback:
        with _directory(backup) as fd:
            if os.fstat(fd).st_mode & 0o077:
                raise ValueError("Открытый доступ к резервной копии")
            records = json.loads(_read(fd, "manifest.json")[0])
    else:
        records = [
            dict(root=root, path=path, ids=ids) for (root, path), ids in groups.items()
        ]
    plan = {}
    for i, record in enumerate(records):
        root, path = record["root"], Path(record["path"])
        target = Path(root) / path
        if any(
            Path(item).is_relative_to(root) and target.is_relative_to(item)
            for item in excluded
        ):
            raise ValueError("Потребитель не выбран для восстановления")
        if (
            root not in roots
            or path.is_absolute()
            or ".." in path.parts
            or target in plan
            or not path.name
        ):
            raise ValueError("Путь не входит в поручение")
        with _directory(target.parent) as fd:
            current, info = _read(fd, target.name)
            if (
                not info.st_mode & 0o200
                or info.st_uid != os.geteuid()
                or info.st_mode & 0o7000
            ):
                raise ValueError(f"Нет прав на замену: {path}")
        if rollback:
            with _directory(backup) as fd:
                original = _read(fd, f"{i}.original")[0]
            installed = _edit(root, path, original, record["ids"])
            updated = _undo(original, installed, current, path)
        else:
            updated = _edit(root, path, current, record["ids"])
        if len(updated.encode()) > LIMIT:
            raise ValueError(f"Слишком большой результат: {path}")
        plan[target] = (current, updated, info)
    if not rollback:
        manifest = json.dumps(records)
        if len(manifest) > LIMIT:
            raise ValueError("Слишком много замен для одной операции")
        with _directory(backup.parent) as fd:
            os.mkdir(backup.name, mode=0o700, dir_fd=fd)
        with _directory(backup) as fd:
            for i, (original, _, _) in enumerate(plan.values()):
                _write(fd, f"{i}.original", original, 0o600)
            _write(fd, "manifest.json", manifest, 0o600)
    for target, (current, updated, info) in plan.items():
        if current != updated:
            _replace(target, current, updated, info)


def apply(roots, approved, *, compatible, backup, **scope):
    """Explicit attestations for each selected, tested cross-version replacement."""
    scope["consumers"] = tuple(scope.get("consumers", ()))
    report = scan(roots, **scope)
    approved = set(approved)
    if not approved or approved != set(compatible):
        raise ValueError(
            "Для каждой одобренной правки подтвердите проверку на обеих версиях"
        )
    groups = defaultdict(list)
    for row in report["findings"]:
        if row["id"] in approved:
            groups[row["root"], row["path"]].append(row["id"])
    if sum(map(len, groups.values())) != len(approved):
        raise ValueError(
            "Предложение устарело, проверьте новые места и согласуйте повторно"
        )
    _change(report["roots"], backup, groups)
    return scan(report["roots"], **scope)


def rollback(roots, backup, **scope):
    selected = [str(_absolute(root)) for root in roots]
    scope["consumers"] = tuple(scope.get("consumers", ()))
    excluded = {str(_absolute(item)) for item in scope["consumers"]} - set(selected)
    _change(selected, backup, excluded=excluded)
    return scan(selected, **scope)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Проверить обращения к прежним навыкам Spydell", allow_abbrev=False
    )
    parser.add_argument("roots", nargs="+", type=Path)
    parser.add_argument("--consumer", action="append", default=[], type=Path)
    parser.add_argument("--coverage-confirmed", action="store_true")
    parser.add_argument("--isolated", action="store_true")
    parser.add_argument("--isolation-verified", action="store_true")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--approve", action="append", metavar="ID")
    action.add_argument("--rollback", type=Path, metavar="BACKUP")
    parser.add_argument("--compatible", action="append", metavar="ID")
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args(argv)
    if bool(args.approve) != bool(args.backup) or bool(args.approve) != bool(
        args.compatible
    ):
        parser.error("--approve, --compatible и --backup указываются вместе")
    scope = dict(
        consumers=args.consumer,
        coverage_confirmed=args.coverage_confirmed,
        isolated=args.isolated,
        isolation_verified=args.isolation_verified,
    )
    try:
        if args.approve:
            result = apply(
                args.roots,
                args.approve,
                compatible=args.compatible,
                backup=args.backup,
                **scope,
            )
        elif args.rollback:
            result = rollback(args.roots, args.rollback, **scope)
        else:
            result = scan(args.roots, **scope)
    except (OSError, ValueError, KeyError, TypeError) as error:
        try:
            result = scan(args.roots, **scope)
        except (OSError, ValueError) as failure:
            parser.error(str(failure))
        result["error"] = str(error)
        result["blockers"].append("operation-failed")
        result["ready"] = False
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if "error" in result else 0 if result["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
