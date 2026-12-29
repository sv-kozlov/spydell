"""Local preferences only. Discovery never runs a client or reads its credentials."""

import hashlib
import json
import os
from pathlib import Path
import tempfile

from .formats import decode_json
from .observations import _read
from .agent_inventory import inventory, safe_name


def choice(agent, provider=None, model=None):
    if not agent or any(not safe_name(x) for x in (agent, provider, model) if x is not None):
        raise ValueError("Укажите имена клиента, провайдера и модели без ключей и параметров запуска")
    if agent in ("off", "current") and (provider or model):
        raise ValueError("Для off и current не указывайте провайдера или модель")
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


QUESTIONS = {
    "review": "Кто проведёт ревью? Текущая модель выполняет внутреннюю проверку без внешнего заключения.",
    "tasks": "Кто будет выполнять задачи?",
}


def decision(root, purpose):
    try:
        selected = preference(root, purpose)
    except (ValueError, OSError):
        return dict(status="invalid", question=QUESTIONS[purpose], selected=None)
    status = "unknown"
    if selected:
        status = {"off": "unavailable", "current": "current"}.get(selected["agent"], "available")
    return dict(status=status, selected=selected, question=None if selected else QUESTIONS[purpose])


def policy(root):
    states = {p: decision(root, p)["status"] for p in QUESTIONS}
    review = {"unavailable": "not_required", "current": "not_required", "available": "by_policy"}
    return dict(**states, external_review=review.get(states["review"], "ask"), authorized=False)


def _options(info):
    host = info["host"]
    label = "Текущая модель" + (f" ({host})" if host else "")
    yield dict(label=label + " · рекомендуется", selection=choice("current"))
    for item in info["candidates"]:
        if not item["installed"]:
            continue
        agent = item["agent"]
        provider, model = item.get("provider"), item.get("model")
        label = " · ".join(filter(None, (agent, provider, model)))
        yield dict(label=label + (" (настройки)" if model else ""), selection=choice(agent, provider, model))
        for row in item["models"]:
            if row["source"] == "cached" or (row["provider"], row["model"]) == (provider, model):
                continue
            source = "недавно" if row["source"] == "recent" else "настроено"
            label = f"{agent} · {row['provider']} · {row['model']} ({source})"
            yield dict(label=label, selection=choice(agent, row["provider"], row["model"]))
    for service in info["providers"]:
        yield dict(label=f"{service['name']} · API (ключ в окружении)",
                   selection=choice("api", service["provider"]))
    yield dict(label="Без дополнительного агента (off)", selection=choice("off"))


def discover(root):
    info = inventory()
    return dict(info, options=list(_options(info)), **{p: decision(root, p) for p in QUESTIONS})


def describe(info):
    lines = ["Исполнители и провайдеры"]
    for number, option in enumerate(info["options"], 1):
        lines.append(f"  {number}. {option['label']}")
    lines.append("Локальная проверка")
    for item in info["candidates"]:
        details = ["команда найдена" if item["installed"] else "нет команды в PATH"]
        if not item["installed"] and item["settings"]:
            details.append("только настройки")
        if item.get("truncated"):
            details.append("показаны первые 12 моделей")
        if item.get("settings_unreadable"):
            details.append("часть настроек не прочитана")
        if item["credentials_file"]:
            details.append("есть файл авторизации")
        details.extend(f"{k}={v}" for k, v in item["permissions"].items())
        cache = [m["model"] for m in item["models"] if m["source"] == "cached"]
        if cache:
            details.append("кеш моделей " + ", ".join(cache))
        lines.append(f"  {item['agent']} · " + " · ".join(details))
    for purpose, title in (("review", "Ревью"), ("tasks", "Исполнение")):
        selected = info[purpose]["selected"]
        if selected:
            lines.append(f"  {title} · сохранено · " + " · ".join(filter(None, selected.values())))
        elif info[purpose]["status"] == "invalid":
            lines.append(f"  {title} · ошибка чтения сохранённого выбора")
    if "mcp" in info:
        access = info["mcp"]
        lines.append("  MCP проекта · " + access["mode"])
        for key, label in (("write", "Запись"), ("denied", "Запреты")):
            if access.get(key):
                lines.append(f"  {label} · " + ", ".join(access[key]))
    if "account" in info:
        account = info["account"]
        status = {"ok": "доступ подтверждён", "missing_key": "нет ключа в окружении",
                  "authorization_denied": "ключ отклонён", "subscription_unavailable": "лимит подписки недоступен",
                  "connection": "нет связи с провайдером"}.get(account["status"], "не удалось проверить доступ")
        lines.append(f"Проверка аккаунта {account['provider']} · {status}")
        if account["status"] == "ok":
            title = "Модели аккаунта" if account["source"] == "account" else "Общий каталог провайдера"
            lines.append(title + " · " + (", ".join(account["models"]) or "пусто"))
    else:
        lines.append("Доступ к аккаунтам по сети не проверялся.")
    lines.append("Модели не запускались. Выбор не разрешает отправку данных или оплату.")
    return "\n".join(lines)


def configure(root, info, options, interactive):
    import sys

    if interactive and any(options.get(p) is None and info[p]["question"] for p in QUESTIONS):
        print(describe(info), file=sys.stderr)
        print("Выберите номер или введите клиент [провайдер [модель]]. Enter — решить позже.", file=sys.stderr)
    updates = {}
    for purpose in QUESTIONS:
        values = options.get(purpose)
        if values is None and interactive and info[purpose]["question"]:
            print(QUESTIONS[purpose], file=sys.stderr)
            try:
                while True:
                    values = input().split()
                    if len(values) != 1:
                        break
                    if values[0].lower() in ("да", "yes"):
                        print("Введите номер или имя клиента.", file=sys.stderr)
                        continue
                    if not values[0].isdecimal():
                        break
                    if len(values[0]) < 5 and 1 <= int(values[0]) <= len(info["options"]):
                        updates[purpose] = info["options"][int(values[0]) - 1]["selection"]
                        values = None
                        break
                    print("Нет такого номера. Выберите вариант из списка.", file=sys.stderr)
            except EOFError:
                break
        if not values:
            continue
        if len(values) > 3 or values[0].lower() in ("yes", "да"):
            raise ValueError("Укажите current, off или имя клиента без ключей")
        if values[0].lower() in ("нет", "no", "off"):
            values = ["off", *values[1:]]
        if len(values) == 3 and values[1] == "-":
            values = [values[0], None, values[2]]
        updates[purpose] = choice(*values)
    for purpose, selection in updates.items():
        save(root, purpose, selection)
        info[purpose] = decision(root, purpose)
    return info
