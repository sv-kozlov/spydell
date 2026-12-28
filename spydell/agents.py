"""Local preferences only. Discovery never runs a client or reads its credentials."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import tomllib

from .formats import decode_json
from .observations import _read

CLIENTS = {
    "codex": ".codex/config.toml", "pi": ".pi/agent/settings.json",
    "claude": ".claude/settings.json", "opencode": ".config/opencode/opencode.json",
    "aider": ".aider.conf.yml", "gemini": ".gemini/settings.json",
}
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,127}")


def choice(agent, provider=None, model=None):
    if not agent or any(not isinstance(x, str) or not NAME.fullmatch(x)
                        for x in (agent, provider, model) if x is not None):
        raise ValueError("Укажите имена клиента, провайдера и модели без ключей и параметров запуска")
    if agent == "off" and (provider or model):
        raise ValueError("Для off не указывайте провайдера или модель")
    return dict(agent=agent, provider=provider, model=model)


def _path(root, purpose):
    if purpose not in ("review", "tasks"):
        raise ValueError("Неизвестное назначение")
    key = hashlib.sha256(os.fsencode(root.resolve())).hexdigest()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    if not config.is_absolute():
        raise ValueError("XDG_CONFIG_HOME должен быть абсолютным")
    return config / "spydell" / "agents" / (key + "-" + purpose + ".json")


def save(root, purpose, selected):
    path = _path(root, purpose)
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.resolve() != path or (path.exists() and not path.is_file()):
        raise ValueError("Проверьте путь настроек агента")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w") as out:
        try:
            json.dump(choice(**selected), out)
            out.flush()
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)


def preference(root, purpose):
    path = _path(root, purpose)
    if not path.exists() and not path.is_symlink():
        return None
    data = decode_json(_read(path).decode())
    if not isinstance(data, dict) or set(data) != {"agent", "provider", "model"}:
        raise ValueError("Не удалось прочитать выбор агента")
    return choice(**data)


def _candidate(name, path):
    result = dict(agent=name, installed=bool(shutil.which(name)), settings=path.is_file())
    if not result["settings"] or path.suffix not in (".json", ".toml"):
        return result
    try:
        text = _read(path).decode()
        data = tomllib.loads(text) if path.suffix == ".toml" else decode_json(text)
        if isinstance(data, dict):
            for field, key in (("provider", "defaultProvider" if name == "pi" else "model_provider"),
                               ("model", "defaultModel" if name == "pi" else "model")):
                value = data.get(key)
                if isinstance(value, str) and NAME.fullmatch(value) and "://" not in value:
                    result[field] = value
    except (ValueError, OSError):
        result["settings_unreadable"] = True
    return result


QUESTIONS = {
    "review": "Is an external reviewer available? Answering no removes the external review requirement.",
    "tasks": "Is an external agent available for other tasks?",
}


def decision(root, purpose):
    try:
        selected = preference(root, purpose)
    except (ValueError, OSError):
        return dict(status="invalid", question=QUESTIONS[purpose], selected=None)
    status = "unknown" if not selected else "unavailable" if selected["agent"] == "off" else "available"
    return dict(status=status, selected=selected, question=None if selected else QUESTIONS[purpose])


def policy(root):
    states = {p: decision(root, p)["status"] for p in QUESTIONS}
    return dict(**states, external_review={"unavailable": "not_required", "available": "by_policy"}
                .get(states["review"], "ask"), authorized=False)


def discover(root):
    options = [_candidate(name, Path.home() / filename) for name, filename in CLIENTS.items()]
    return dict(authorized=False, candidates=[item for item in options if item["installed"] or item["settings"]],
                **{p: decision(root, p) for p in QUESTIONS})


def configure(root, info, options, interactive):
    import sys

    if interactive:
        for item in info["candidates"]:
            print("  " + " ".join(item[k] for k in ("agent", "provider", "model") if k in item),
                  "settings found" if item["settings"] else "client on PATH", file=sys.stderr)
    updates = {}
    for purpose in QUESTIONS:
        values = options.get(purpose)
        if values is None and interactive and info[purpose]["question"]:
            print(QUESTIONS[purpose], "Enter no or a client name [provider [model]]. Press Enter to decide later.",
                  file=sys.stderr)
            try:
                values = input().split()
                if len(values) == 1 and values[0].lower() in ("да", "yes"):
                    print("Enter a client name [provider [model]]. Press Enter to decide later.", file=sys.stderr)
                    values = input().split()
            except EOFError:
                break
        if not values:
            continue
        if len(values) > 3 or values[0].lower() in ("yes", "да"):
            raise ValueError("Укажите имя внешнего клиента либо off, без ключей")
        if values[0].lower() in ("нет", "no", "off"):
            values = ["off", *values[1:]]
        updates[purpose] = choice(*values)
    for purpose, selection in updates.items():
        save(root, purpose, selection)
        info[purpose] = decision(root, purpose)
    return info
