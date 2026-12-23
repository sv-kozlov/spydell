"""Small action-level compatibility checks. No discovery of other installations."""

import os
import sys
from functools import lru_cache
from pathlib import Path

import yaml

PACKAGE = Path(__file__).resolve().parent
SCHEMAS = {
    "spydell": (
        {"proposal", "specs", "qa-plan", "design", "tasks"},
        {"proposal", "specs", "design", "tasks"},
    ),
    "spydell-design": ({"proposal", "tasks"}, {"proposal", "tasks"}),
}


def stamp(path):
    try:
        info = path.stat()
        return (
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
        )
    except OSError:
        return None


def runtime():
    files = sorted(PACKAGE.glob("*.py"))
    if Path(sys.argv[0]).name == "spydell":
        files.append(Path(sys.argv[0]))
    return tuple((f, stamp(f)) for f in files)


LOADED = runtime()


@lru_cache(maxsize=32)
def schema_version(file, name, revision):
    if not revision:
        raise ValueError("нет schema.yaml")
    try:
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        artifacts, required = SCHEMAS[name]
        ids = [row["id"] for row in data["artifacts"]]
        apply = data["apply"]
        tracks = apply.get("tracks") if isinstance(apply, dict) else None
        if tracks not in ("tasks.md", "**/tasks.md"):
            raise ValueError(
                "по apply.tracks нельзя определить полный список задач. "
                'Для одного файла укажите tasks.md, для нескольких — "**/tasks.md" '
                "в apply.tracks и в generates артефакта tasks"
            )
        if tracks == "**/tasks.md" and any(
            row.get("generates") != tracks for row in data["artifacts"] if row["id"] == "tasks"
        ):
            raise ValueError(
                'для поиска всех списков задач укажите "**/tasks.md" '
                "и в generates артефакта tasks, и в apply.tracks"
            )
        valid = (
            data["name"] == name
            and type(data["version"]) is int
            and data["version"] == 1
            and artifacts.issubset(ids)
            and len(ids) == len(set(ids))
            and set(apply["requires"]) == required
        )
    except (OSError, KeyError, TypeError, UnicodeError, yaml.YAMLError):
        valid = False
    if not valid:
        raise ValueError("несовместимые версия, документы или apply")
    return data["version"]


def schema_file(root, name):
    local = root / "openspec/schemas" / name
    user = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    folder = (
        local
        if local.exists() or local.is_symlink()
        else user / "openspec/schemas" / name
    )
    return folder / "schema.yaml"


def check_schema(root, name, *, report=None):
    if name not in SCHEMAS:
        return None
    file = schema_file(root, name)
    try:
        if file.parent == root / "openspec/schemas" / name and not file.resolve().is_relative_to(root):
            raise ValueError("схема за границей проекта")
        if report is not None:
            report["path"] = str(file.resolve())
            report["action"] = "apply"
            try:
                version = yaml.safe_load(file.read_text(encoding="utf-8"))["version"]
                if type(version) is int:
                    report["version"] = version
            except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError):
                pass
        return {
            "name": name,
            "path": str(file.resolve()),
            "version": schema_version(file, name, stamp(file)),
        }
    except (ValueError, OSError) as exc:
        raise ValueError(
            f"{name} ({file}): {exc}. Для проверки пакета восстановите совместимую схему и повторите запрос."
        ) from None


def runtime_issue():
    if runtime() != LOADED:
        return "Сборка Spydell изменилась. Для проверки пакета или справки перезапустите CLI или MCP."
    return None


def entry_valid(base, name, text):
    if name not in {
        "spydell",
        "spydell-plan",
        "spydell-spec",
        "spydell-implement",
        "spydell-verify",
    }:
        return True
    link = (
        "references/entry.md" if name == "spydell" else "../spydell/references/entry.md"
    )
    file = base / "spydell/references/entry.md"
    return (
        f"]({link})" in text
        and file.resolve().is_relative_to((base / "spydell").resolve())
        and file.is_file()
        and bool(file.read_text(encoding="utf-8").strip())
    )


def skill_issue(action):
    """Check only the skill bound to this action by the operator."""
    skills = os.environ.get("SPYDELL_SKILLS_DIR")
    if not skills:
        return None
    name = {
        "plan": "spydell-plan",
        "spec": "spydell-spec",
        "tasks": "spydell-spec",
        "update": "spydell-spec",
        "implement": "spydell-implement",
        "verify": "spydell-verify",
    }.get(action, "spydell")
    path = Path(skills) / name / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8")
        metadata = yaml.safe_load(text.split("---", 2)[1])
        valid = metadata["name"] == name and entry_valid(Path(skills), name, text)
    except (OSError, ValueError, TypeError, KeyError, IndexError, yaml.YAMLError):
        valid = False
    if not valid:
        return f"Для {action} проверьте совместимость навыка {name} по пути {path} и выбор SPYDELL_SKILLS_DIR."
    return None
