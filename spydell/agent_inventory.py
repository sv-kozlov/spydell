"""Bounded local inventory. Never run agents, expand commands or open credential stores."""

import os
from pathlib import Path
import re
import shutil
import tomllib

from .formats import decode_json
from .observations import _read

NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,127}")
# API routes use provider hosts. Client-specific model IDs keep their own namespaces.
PROVIDERS = {
    "OpenRouter": ("openrouter.ai", "OPENROUTER_API_KEY"),
    "OpenCode Go": ("opencode.ai", "OPENCODE_GO_API_KEY"),
    "OpenAI": ("api.openai.com", "OPENAI_API_KEY"),
    "Anthropic": ("api.anthropic.com", "ANTHROPIC_API_KEY"),
    "Gemini": ("generativelanguage.googleapis.com", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "DeepSeek": ("api.deepseek.com", "DEEPSEEK_API_KEY"),
    "Mistral": ("api.mistral.ai", "MISTRAL_API_KEY"),
    "Groq": ("api.groq.com", "GROQ_API_KEY"),
    "xAI": ("api.x.ai", "XAI_API_KEY"),
    "SubQ": ("api.subq.ai", "SUBQ_API_KEY"),
}


def safe_name(value):
    if (isinstance(value, str) and NAME.fullmatch(value) and "://" not in value
            and not value.lower().startswith(("sk-", "ghp_", "github_pat_", "aiza", "bearer:", "xai-"))
            and not any(value == os.environ.get(key) for _, *keys in PROVIDERS.values() for key in keys)):
        return value


def _directory(variable, default):
    path = Path(os.environ.get(variable) or default)
    return path if path.is_absolute() else default


def _paths():
    home = Path.home()
    config = _directory("XDG_CONFIG_HOME", home / ".config")
    data = _directory("XDG_DATA_HOME", home / ".local/share")
    codex = _directory("CODEX_HOME", home / ".codex")
    pi = _directory("PI_CODING_AGENT_DIR", home / ".pi/agent")
    claude = _directory("CLAUDE_CONFIG_DIR", home / ".claude")
    return {
        "codex": (codex / "config.toml", codex / "auth.json"),
        "pi": (pi / "settings.json", pi / "auth.json"),
        "opencode": (config / "opencode/opencode.json", data / "opencode/auth.json"),
        "claude": (claude / "settings.json", claude / ".credentials.json"),
        "gemini": (home / ".gemini/settings.json", home / ".gemini/oauth_creds.json"),
        "aider": (home / ".aider.conf.yml", None),
    }


def _config(path, item):
    try:
        if path.is_file():
            text = _read(path).decode()
            data = tomllib.loads(text) if path.suffix == ".toml" else decode_json(text)
            if isinstance(data, dict):
                return data
            item["settings_unreadable"] = True
    except (OSError, ValueError, RuntimeError):
        item["settings_unreadable"] = True
    return {}


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _permissions(name, data):
    if name == "codex":
        values = {"sandbox_mode": data.get("sandbox_mode"), "approval_policy": data.get("approval_policy")}
        modes = ("read-only", "workspace-write", "danger-full-access", "untrusted", "on-failure", "on-request", "never")
    elif name == "opencode":
        permission = data.get("permission")
        values = {k: _dict(permission).get(k) for k in ("read", "edit", "bash", "webfetch", "task")}
        values["default"] = permission
        modes = ("allow", "ask", "deny")
    elif name == "claude":
        rules = _dict(data.get("permissions"))
        values = {"defaultMode": rules.get("defaultMode")}
        modes = ("default", "acceptEdits", "plan", "dontAsk", "bypassPermissions", "auto")
        counts = {k: len(rules[k]) for k in ("allow", "ask", "deny") if isinstance(rules.get(k), list)}
        if rules.get("defaultMode") in modes:
            counts.update(values)
        return counts
    else:
        return {}
    return {k: v for k, v in values.items() if v in modes}


def _models(name, path, data, item):
    """Offer configured defaults first. Recent and cached names are only hints."""
    provider = safe_name(data.get("defaultProvider" if name == "pi" else "model_provider"))
    model = data.get("defaultModel" if name == "pi" else "model")
    if name == "claude" and not model:
        model = _dict(data.get("env")).get("ANTHROPIC_MODEL")
    if name == "gemini":
        model = _dict(model).get("name", model)
    model = safe_name(model)
    if name == "opencode" and model and "/" in model:
        provider, model = map(safe_name, model.split("/", 1))
    if provider:
        item["provider"] = provider
    if model:
        item["model"] = model
    if name == "pi":
        for entry in _list(data.get("enabledModels")):
            if isinstance(entry, str) and "/" in entry:
                vendor, identifier = entry.split("/", 1)
                yield vendor, identifier, "configured"
        providers = _config(path.with_name("models.json"), item).get("providers")
        for key, spec in _dict(providers).items():
            for entry in _list(_dict(spec).get("models")):
                yield key, _dict(entry).get("id"), "configured"
    if name == "opencode":
        for key, spec in _dict(data.get("provider")).items():
            for key_id in _dict(_dict(spec).get("models")):
                yield key, key_id, "configured"
        state = _directory("XDG_STATE_HOME", Path.home() / ".local/state")
        recent = _config(state / "opencode/model.json", item)
        for row in _list(recent.get("recent")):
            yield _dict(row).get("providerID"), _dict(row).get("modelID"), "recent"
    if name == "codex" and provider in (None, "openai"):
        cache = _config(path.with_name("models_cache.json"), item)
        for row in _list(cache.get("models")):
            if _dict(row).get("visibility") == "list":
                yield "openai", row.get("slug"), "cached"


def _candidate(name, path, auth):
    item = dict(agent=name, installed=bool(shutil.which(name)), settings=path.is_file(),
                credentials_file=bool(auth and auth.is_file()), models=[])
    data = _config(path, item) if path.suffix in (".json", ".toml") else {}
    item["permissions"] = _permissions(name, data)
    seen = set()
    for provider, model, source in _models(name, path, data, item):
        if not safe_name(provider) or not safe_name(model) or (provider, model) in seen:
            continue
        seen.add((provider, model))
        if len(seen) > 12:
            item["truncated"] = True
            break
        item["models"].append(dict(provider=provider, model=model, source=source))
    return item


def inventory():
    signals = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDECODE", "opencode": "OPENCODE",
               "pi": "PI_CODING_AGENT_SESSION_ID", "gemini": "GEMINI_CLI"}
    active = [name for name, key in signals.items() if os.environ.get(key)]
    clients = []
    for name, paths in _paths().items():
        try:
            item = _candidate(name, *paths)
        except (OSError, RuntimeError):
            item = dict(agent=name, installed=bool(shutil.which(name)), settings=False,
                        settings_unreadable=True, models=[], permissions={}, credentials_file=False)
        if any(item.get(k) for k in ("installed", "settings", "models", "credentials_file", "settings_unreadable")):
            clients.append(item)
    return dict(host=active[0] if len(active) == 1 else None, candidates=clients,
                providers=[dict(name=name, provider=host, key_present=True)
                           for name, (host, *keys) in PROVIDERS.items()
                           if any(os.environ.get(key, "").strip() for key in keys)],
                authorized=False)
