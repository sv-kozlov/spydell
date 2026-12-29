"""Bound the native OpenSpec read operations to an explicitly selected checkout."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import compat


class StateError(ValueError):
    """No trustworthy OpenSpec snapshot is available."""


def _git(root, *args, data=None, allowed=(0,)):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1")
    try:
        proc = subprocess.run(['git', '--no-optional-locks', *args], cwd=root, env=env,
                              input=data, capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise StateError('Для проверки рабочей копии нужен доступный Git') from exc
    if proc.returncode not in allowed:
        raise StateError('Не удалось проверить рабочую копию Git: ' + os.fsdecode(proc.stderr).strip())
    return os.fsdecode(proc.stdout)


def _repository(root):
    return next((p for p in (root, *root.parents) if (p / '.git').exists()), None)


def check_roots(code, planning):
    """A separate planning repository is valid. Two checkouts of one repo are not."""
    left, right = _repository(code), _repository(planning)
    if left and right and left != right:
        def common(path):
            return (path / _git(path, 'rev-parse', '--git-common-dir').rstrip('\n')).resolve()
        if common(left) == common(right):
            raise StateError('Исходники и документы выбраны из разных рабочих копий одного репозитория. '
                             'Проверьте --root и --planning-root.')


def within(root: Path, path: Path) -> Path:
    real = path.resolve()
    if not real.is_relative_to(root):
        raise StateError(f"Путь за границей {root}: {path}")
    return real


def identifier(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", value) or value == "archive":
        raise StateError("Недопустимый идентификатор")
    return value


def _settings(root):
    folder = root / "openspec"
    paths = [folder / name for name in ("config.yaml", "config.yml", "priorities.md", "changes")]
    paths.extend(compat.schema_file(root, name) for name in compat.SCHEMAS)
    return tuple((p, compat.stamp(p)) for p in paths)


@dataclass(frozen=True)
class _Catalog:
    """One native project listing, shared only within the current queue request."""

    project: "Project"
    names: tuple[str, ...]
    settings: tuple

    def check_current(self):
        if self.settings != _settings(self.project.planning):
            raise StateError("Изменились настройки OpenSpec или состав пакетов. Повторите проверку.")


@dataclass(frozen=True)
class Snapshot:
    directory: Path
    schema: str
    status: dict
    apply: dict
    valid: bool
    files: dict | None = None
    catalog: _Catalog | None = None

    def check_current(self, fallback=None):
        if self.catalog is not None:
            self.catalog.check_current()
        files = self.files if self.files is not None else fallback
        if files is not None and stamp(self.directory) != files:
            raise StateError("Пакет изменился во время проверки")


@dataclass(frozen=True)
class Project:
    root: Path
    planning: Path | None = None
    store: str | None = None

    def __post_init__(self):
        for key, p in (("root", self.root), ("planning", self.planning or self.root)):
            if not p.is_dir():
                raise StateError(f"Нет каталога {p}")
            object.__setattr__(self, key, p.resolve(strict=True))
        if self.store:
            identifier(self.store)
        if self.root != self.planning:
            check_roots(self.root, self.planning)

    def _json(self, *args) -> dict:
        argv = ["openspec", *args, "--json"]
        if self.store:
            argv += ["--store", self.store]
        try:
            result = subprocess.run(
                argv,
                check=False,
                cwd=self.planning,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=25,
                env={**os.environ, "OPENSPEC_TELEMETRY": "0", "DO_NOT_TRACK": "1"},
            )
            data = json.loads(result.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            raise StateError(
                f"Нельзя проверить openspec {args[0]} ({type(exc).__name__})"
            ) from exc
        if not isinstance(data, dict) or (result.returncode and args[0] != "validate"):
            raise StateError(f"Ошибка openspec {args[0]}")
        if args[0] != "validate" or "root" in data:
            info = data.get("root") or {}
            if not info.get("path") or Path(info["path"]).resolve() != self.planning:
                raise StateError(
                    f"OpenSpec выбрал другой корень вместо {self.planning}"
                )
            if self.store and info.get("store_id") and info["store_id"] != self.store:
                raise StateError("Подменено хранилище OpenSpec")
        return data

    def _check_paths(self):
        for name in (
            "openspec",
            "openspec/config.yaml",
            "openspec/config.yml",
            "openspec/changes",
            "openspec/schemas",
        ):
            within(self.planning, self.planning / name)
    def context(self):
        self._check_paths()
        context = self._json("context")
        if self.store and context["root"].get("store_id") != self.store:
            raise StateError("Хранилище не подтверждено")
        return context

    def catalog(self):
        settings = _settings(self.planning)
        from concurrent.futures import ThreadPoolExecutor

        self._check_paths()
        # Validate both independent responses before using names as paths.
        with ThreadPoolExecutor(max_workers=1) as pool:
            listing_request = pool.submit(self._json, "list")
            self.context()
            listing = listing_request.result().get("changes")
        if not isinstance(listing, list) or not all(
            isinstance(x, dict) and isinstance(x.get("name"), str) for x in listing
        ):
            raise StateError("Нет списка пакетов OpenSpec")
        # Only the queue uses every name as a path. A single-package read
        # must remain possible when another directory has a nonstandard name.
        names = tuple(x["name"] for x in listing)
        catalog = _Catalog(self, names, settings)
        catalog.check_current()
        return catalog

    def read(self, change: str, *, catalog=None) -> Snapshot:
        try:
            identifier(change)
            if catalog is None:
                catalog = self.catalog()
            elif catalog.project != self:
                raise StateError("Список пакетов другого проекта")
            else:
                catalog.check_current()
            if catalog.names.count(change) != 1:
                raise StateError(
                    f"Изменение не найдено однозначно (change={change}). "
                    "Укажите точное имя пакета OpenSpec в change, номер задачи в task, номер проверки в case."
                )
            return self._snapshot(change, catalog)
        except (KeyError, AttributeError, TypeError, IndexError) as exc:
            raise StateError("Неполный ответ OpenSpec") from exc

    def _snapshot(self, change: str, catalog: _Catalog) -> Snapshot:
        from concurrent.futures import ThreadPoolExecutor

        directory = self.planning / "openspec" / "changes" / change
        if not directory.is_dir() or directory.resolve() != directory:
            raise StateError(f"Не найден однозначный каталог изменения {change}")
        for folder, dirs, files in directory.walk(on_error=_fail):
            for name in dirs + files:
                path = folder / name
                if path.is_symlink() or not (
                    path.is_dir() or path.is_file() and path.stat().st_nlink == 1
                ):
                    raise StateError(f"Непроверенный путь в пакете: {path}")
        before = stamp(directory)
        status = self._json("status", "--change", change)
        schema = status.get("schemaName")
        try:
            compat.check_schema(self.planning, schema)
        except ValueError as exc:
            raise StateError(str(exc)) from exc
        # Independent native reads, bounded to two processes per snapshot.
        with ThreadPoolExecutor(max_workers=1) as pool:
            validation = pool.submit(self._json, "validate", change, "--type", "change", "--strict")
            apply = self._json("instructions", "apply", "--change", change)
            check = validation.result()
        for payload, key in [(status, "changeRoot"), (apply, "changeDir")]:
            if (
                not schema
                or payload.get("schemaName") != schema
                or payload.get("changeName") != change
                or Path(payload.get(key, "")).resolve() != directory
            ):
                raise StateError("Не совпадают пакет или схема OpenSpec")
        for meta in status.get("artifactPaths", {}).values():
            for path in meta.get("existingOutputPaths", []):
                within(directory, Path(path))
        for paths in apply.get("contextFiles", {}).values():
            for path in paths:
                within(directory, Path(path))
        if (
            apply.get("state") not in {"ready", "blocked", "all_done"}
            or not status.get("artifacts")
            or not isinstance(apply.get("taskTrackingConfigured"), bool)
        ):
            raise StateError("Неполное состояние CLI")
        if apply["taskTrackingConfigured"]:
            tasks = apply.get("tasks", [])
            progress = apply.get("progress", {})
            if (
                not apply.get("unavailableTrackingFiles")
                and apply["state"] != "blocked"
            ) and (
                progress.get("total") != len(tasks)
                or progress.get("complete") != sum(t["done"] for t in tasks)
            ):
                raise StateError("Не совпадают задачи и счётчики CLI")
            contents = {}
            for task in tasks:
                source = within(directory, Path(task["sourcePath"]))
                if source not in contents:
                    contents[source] = source.read_text(encoding="utf-8").splitlines()
                number = task["line"]
                done, description, _ = task_paragraph(contents[source], number)
                if description != task["description"] or done != task["done"]:
                    raise StateError(f"Строка {source.name}:{number} изменилась")
        items = check.get("items", [])
        valid = (
            len(items) == 1
            and items[0].get("id") == change
            and items[0].get("type") == "change"
            and items[0].get("valid") is True
        )
        snapshot = Snapshot(directory, schema, status, apply, valid, before, catalog)
        snapshot.check_current()
        return snapshot


def _fail(error):
    raise StateError("Пакет недоступен") from error


def stamp(directory):
    from .glossary import project_stamp

    return project_stamp(directory) | {
        f: (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
        for f in directory.rglob("*")
        if f.is_file()
        for stat in [f.stat()]
    }


# OpenSpec 2.4.1 compares a checkbox and its first Markdown paragraph.
_BOX = re.compile(
    r"^\s*(?:[-*+]|\d{1,9}[.)])\s*\[(?:\s*([^\]\s]?)\s*\](?![([])|\s+\])\s*(.*)"
)
_END = re.compile(
    r"^(?:#{1,6}(?:\s|$)|```|~~~|>|<[!?]|(?:=+|-+)$|([-*_])(?:\s*\1){2,}$|(?:[-*+]|\d{1,9}[.)])(?:\s|$))"
)


def task_paragraph(lines: list[str], number: int) -> tuple[bool, str, int]:
    """Return checked, description and exclusive line offset, given a 1-based line."""
    box = _BOX.match(lines[number - 1]) if 0 < number <= len(lines) else None
    if not box:
        raise StateError(f"Нет задачи в строке {number}")
    parts = [box[2].strip()]
    end = number
    while end < len(lines):
        line = lines[end].strip()
        if not line or _BOX.match(line) or _END.match(line):
            break
        head = parts[-1]
        if (len(head) - len(head.rstrip("\\"))) % 2:
            parts[-1] = head[:-1].rstrip()
        parts.append(line)
        end += 1
    return (box[1] or "").lower() == "x", " ".join(filter(None, parts)), end
