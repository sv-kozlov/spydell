"""Read-only local diagnostics. Never launch a command discovered in client settings."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml

from .compat import PACKAGE, check_schema, entry_valid
from .state import identifier, within

SKILLS = (
    "spydell",
    "spydell-plan",
    "spydell-spec",
    "spydell-implement",
    "spydell-verify",
    "spydell-grilling",
    "spydell-interviewer",
    "spydell-glossary",
    "spydell-roadmap",
    "spydell-spec-review",
    "spydell-qa",
    "spydell-ui-design",
    "spydell-ui-review",
    "spydell-pencil",
    "spydell-critic",
    "spydell-retro",
    "spydell-architecture",
)


def valid_skill(file):
    try:
        _, front, body = file.read_text(encoding="utf-8").split("---", 2)
        data = yaml.safe_load(front)
        return (
            data["name"] == file.parent.name
            and bool(data["description"].strip())
            and bool(body.strip())
            and entry_valid(file.parent.parent, file.parent.name, body)
        )
    except (ValueError, OSError, TypeError, AttributeError, KeyError, yaml.YAMLError):
        return False


def fingerprint(folder):
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.suffix not in {".md", ".py", ".go", ".yaml", ".json", ".html"} or not path.is_file():
            continue
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError("Внешняя ссылка в сборке")
        digest.update(
            path.relative_to(folder).as_posix().encode()
            + b"\0"
            + path.read_bytes()
            + b"\0"
        )
    return digest.hexdigest()


def package_info(folder):
    if (folder.parent / "pyproject.toml").is_file():
        with (folder.parent / "pyproject.toml").open("rb") as stream:
            version = tomllib.load(stream)["project"]["version"]
    else:
        (metadata,) = folder.parent.glob("spydell-*.dist-info/METADATA")
        version = next(
            line[9:]
            for line in metadata.read_text().splitlines()
            if line.startswith("Version: ")
        )
    return dict(package=str(folder), version=version, build=fingerprint(folder))


def describe(executable):
    """Recognize uv virtual environments by layout, without running unknown code."""
    real = executable.resolve()
    result = dict(path=str(executable), target=str(real), status="unknown")
    if not real.is_file() or not os.access(real, os.X_OK):
        return dict(result, status="problem")
    result["launcher"] = hashlib.sha256(real.read_bytes()).hexdigest()
    try:
        (folder,) = (real.parent.parent / "lib").glob("python*/site-packages/spydell")
        result.update(package_info(folder))
        result["status"] = "ok"
    except (OSError, ValueError, KeyError, StopIteration):
        pass
    return result


def commands():
    entries = {}
    for entry in os.get_exec_path():
        path = Path(entry).absolute() / "spydell"
        if path.is_file() and os.access(path, os.X_OK):
            real = path.resolve()
            if real not in entries:
                entries[real] = describe(path)
            aliases = entries[real].setdefault("aliases", [])
            if str(path) not in aliases:
                aliases.append(str(path))
    return list(entries.values())


def openspec_config(project, *, bundle=False):
    """Report local config scope and references without fetching or trusting stores."""
    paths = [project.planning / 'openspec' / name for name in ('config.yaml', 'config.yml')]
    present = [p for p in paths if p.exists() or p.is_symlink()]
    result = {'status': 'unknown', 'root': str(project.root), 'planning': str(project.planning),
              'store': project.store, 'scope': 'local config only', 'warnings': [], 'references': []}
    if bundle:
        from .bundle_history import preflight

        result['bundle'] = preflight(project.planning)
    if not present:
        return result
    if (len(present) != 1 or present[0].is_symlink() or present[0].resolve() != present[0]
        or not present[0].is_file() or present[0].stat().st_nlink != 1):
        return {**result, 'status': 'problem', 'warnings': ['Неоднозначный файл конфигурации']}
    try:
        data = yaml.safe_load(present[0].read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError()
    except (OSError, UnicodeError, yaml.YAMLError, ValueError):
        return {**result, 'status': 'problem', 'warnings': ['Конфигурация недоступна или неверна']}
    known = {'schema', 'context', 'rules', 'operations', 'store', 'references', 'skillsScope', 'lifecycle', 'presets'}
    result['warnings'].extend(f'Неизвестное поле конфигурации: {key}' for key in data if key not in known)
    refs = data.get('references', [])
    if not isinstance(refs, list):
        result['warnings'].append('references должен быть списком')
        refs = []
    stores = None
    if refs:
        try:
            command = subprocess.run(['openspec', 'store', 'list', '--json'], cwd=project.planning,
                                     stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
                                     env={**os.environ, 'OPENSPEC_TELEMETRY': '0', 'DO_NOT_TRACK': '1'}, check=True)
            stores = {row['id']: row['root'] for row in json.loads(command.stdout)['stores']}
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            result['warnings'].append('Регистрация внешних хранилищ недоступна')
    for ref in refs:
        name = ref if isinstance(ref, str) else ref.get('id') if isinstance(ref, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', name):
            result['warnings'].append('Некорректная ссылка на хранилище')
            continue
        root = stores.get(name) if stores is not None else None
        specs = Path(root) / 'openspec/specs' if isinstance(root, str) else None
        result['references'].append({'id': name, 'registered': name in stores if stores is not None else None,
                                     'available': specs.is_dir() if specs else False if stores is not None else None,
                                     'content_read': False, 'trusted': False})
    result['presets_configured'] = isinstance(data.get('presets'), list) and bool(data['presets'])
    result['status'] = 'warning' if result['warnings'] or any(r['available'] is False for r in result['references']) else 'ok'
    return result


def client(config, kind, current):
    row = dict(config=str(config), status="unknown", live="unknown")
    if not config.is_file():
        return row
    try:
        with config.open("rb") as stream:
            data = tomllib.load(stream) if kind == "codex" else json.load(stream)
        servers = data.get("mcp_servers" if kind == "codex" else "mcpServers", {})
        service = servers.get("spydell")
        if not service:
            return row
        command, args = service.get("command"), service.get("args", [])
        if (
            command == "python3"
            and isinstance(args, list)
            and args[:-1] in (["-I", "-c"], ["-c"])
            and isinstance(args[-1], str) and args[-1].strip()
            and service.get("env", {}).get("SPYDELL_PLUGIN_ROOT") == "${CLAUDE_PLUGIN_ROOT}"
            and service.get("enabled") is not False
        ):
            return dict(row, reason="Запуск через плагин требует проверки в клиенте")
        if (
            not isinstance(command, str)
            or not isinstance(args, list)
            or not args
            or args[-1] != "mcp"
            or service.get("enabled") is False
        ):
            return dict(
                row, status="problem", reason="Проверьте команду и аргумент mcp"
            )
        if not os.path.isabs(command) or Path(command).name != "spydell":
            return dict(row, reason="Фактический путь требует подтверждения клиента")
        # Do not echo arbitrary configuration arguments in diagnostics.
        for i, arg in enumerate(args[:-1]):
            if arg == "--root" or arg.startswith("--root="):
                value = args[i + 1] if arg == "--root" else arg.split("=", 1)[1]
                if "explicit_root" in row or not os.path.isabs(value):
                    return dict(
                        row, status="problem", reason="Неоднозначный корень клиента"
                    )
                row["explicit_root"] = str(Path(value).resolve())
        observed = describe(Path(command))
        row["configured"] = observed
        if (
            observed["status"] == "problem"
            or observed.get("build", current["build"]) != current["build"]
            or observed.get("version", current["version"]) != current["version"]
        ):
            return dict(
                row,
                status="problem",
                reason="Команда отсутствует или сборка отличается",
            )
        if current.get("target") and current["target"] != observed["target"]:
            return dict(row, status="problem", reason="Другой исполняемый файл")
        row["match"] = observed["status"]
    except (ValueError, OSError, AttributeError, TypeError):
        return dict(
            row,
            status="problem",
            reason="Настройка недоступна или имеет неверный формат",
        )
    return row


def skill_report(project, additional):
    codex = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    dirs = [
        project.root / ".agents/skills",
        project.root / ".claude/skills",
        codex / "skills",
        Path.home() / ".agents/skills",
        Path.home() / ".claude/skills",
        *additional,
    ]
    dirs.extend((codex / "plugins/cache/spydell/spydell").glob("*/skills"))
    rows = []
    for base in dict.fromkeys(dirs):
        entries = sorted(base.glob("spydell*/SKILL.md"))
        if not entries and base not in additional:
            continue
        found = {f.parent.name for f in entries}
        missing = sorted(set(SKILLS) - found)
        obsolete = sorted(
            found
            & {
                "spydell-" + k
                for k in ("triz", "systems", "ai-agents", "evaluator", "unslop")
            }
        )
        invalid = [f.parent.name for f in entries if not valid_skill(f)]
        row = dict(
            invalid=invalid,
            path=str(base),
            scope="project" if base.is_relative_to(project.root) else "installation",
            status="problem" if missing or obsolete or invalid else "ok",
            missing=missing,
            obsolete=obsolete,
        )
        try:
            row["copies"] = {f.parent.name: str(f.resolve()) for f in entries}
            row["builds"] = {f.parent.name: fingerprint(f.parent) for f in entries}
        except (ValueError, OSError):
            row["status"] = "problem"
        rows.append(row)
    return dict(
        locations=rows,
        selection="unknown",
        duplicates=sorted(
            name
            for name in set().union(*(row.get("copies", {}) for row in rows))
            if len({r["copies"][name] for r in rows if name in r.get("copies", {})}) > 1
        ),
    )


def observed(row, proof, project, current):
    # A recorded call is evidence about that observation only. Do not start a client.
    if row.get("explicit_root", str(project.root)) != str(project.root):
        return dict(
            row,
            live="problem",
            status="problem",
            reason="В настройках другой корень проекта",
        )
    if proof is None:
        return row
    if not isinstance(proof, dict) or not proof.get("success") is True:
        return dict(row, live="problem", status="problem")
    expected = current["version"] + "+" + current["build"]
    confirmed = (
        proof.get("root") == str(project.root)
        and proof.get("server_version") == expected
        and proof.get("method") in ("ask", "execute", "init")
        and proof.get("target") == current.get("target")
        and bool(current.get("target"))
        and row.get("configured", {}).get("target") == proof.get("target")
        and row.get("match") == "ok"
    )
    result = "ok" if confirmed else "problem"
    return dict(row, status=result, live=result, evidence="operator-observation")


def diagnostics(
    project,
    change=None,
    documents=(),
    skills=(),
    codex=None,
    claude=None,
    observations=None,
    bundle=False,
):
    records = json.loads(observations.read_bytes()) if observations else {}
    if not isinstance(records, dict):
        raise ValueError("Ожидается объект наблюдений MCP")

    info = package_info(PACKAGE)
    if Path(sys.argv[0]).name == "spydell":
        info.update(target=str(Path(sys.argv[0]).resolve()))
    cli = shutil.which("openspec")
    native = dict(path=cli, status="unknown")
    if cli:
        try:
            v = subprocess.check_output(
                [cli, "--version"],
                cwd=project.planning,
                text=True,
                timeout=10,
                env={**os.environ, "OPENSPEC_TELEMETRY": "0", "DO_NOT_TRACK": "1"},
                stderr=subprocess.DEVNULL,
            ).strip()
            if re.fullmatch(r"\d+\.\d+\.\d+", v):
                native.update(version=v, status="ok" if v == "2.4.1" else "unknown")
        except (OSError, subprocess.SubprocessError):
            native["status"] = "problem"
    schema = {"status": "unknown"}
    checks = []
    paths = list(documents)
    if change:
        change = identifier(change)
        try:
            project.context()
            status = project._json("status", "--change", change)
            name = identifier(status["schemaName"])
            schema["name"] = name
            try:
                active = check_schema(project.planning, name, report=schema)
            except ValueError as exc:
                active = None
                schema.update(status="problem", reason=str(exc))
            if active:
                schema.update(active, status="ok")
            for item in status["artifactPaths"].values():
                for path in item.get("existingOutputPaths", []):
                    paths.append(
                        within(project.planning, Path(path)).relative_to(
                            project.planning
                        )
                    )
        except (ValueError, OSError, KeyError, TypeError, AttributeError):
            schema.update(
                status="problem",
                action="apply",
                reason="Проверьте CLI, выбранный пакет, версию схемы и apply",
            )
    for path in dict.fromkeys(paths):
        try:
            f = within(project.planning, project.planning / path)
            if not f.is_file():
                raise OSError()
            with f.open("rb") as stream:
                stream.read(1)
            checks.append(dict(path=str(path), status="ok"))
        except (ValueError, OSError):
            checks.append(dict(path=str(path), status="problem"))
    codex = (
        codex or Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
    )
    claude = claude or (
        project.root / ".mcp.json"
        if (project.root / ".mcp.json").exists()
        else Path.home() / ".claude.json"
    )
    return dict(
        root=str(project.root),
        planning=str(project.planning),
        running=info,
        commands=commands(),
        openspec=native,
        openspec_config=openspec_config(project, bundle=bundle),
        schema=schema,
        documents=checks,
        skills=skill_report(project, skills),
        codex=observed(
            client(codex, "codex", info), records.get("codex"), project, info
        ),
        claude=observed(
            client(claude, "claude", info), records.get("claude"), project, info
        ),
        authorized=False,
    )
