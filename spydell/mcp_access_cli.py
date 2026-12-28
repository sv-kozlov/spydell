"""Interactive operator interface, separate from the MCP server."""

import shlex
import sys
from dataclasses import replace

from .mcp_access import DENIALS, RULES, load, save
from .mcp_catalog import REGISTRY
from .state import Project


def _effective(policy):
    result = set()
    for rule, key in RULES.items():
        args = {}
        if key == "resource_edit":
            _, mode, kind = rule.split(".")
            args = {"resource": {"mode": mode, "kind": kind}}
        if policy.allowed(key, args):
            result.add(rule)
    return result


def _names(names):
    return ", ".join(sorted(names)) or "—"


def _preview(policy, action, target):
    if action == "mode":
        return replace(policy, mode=target)
    if target not in (RULES if action == "allow" else DENIALS):
        raise ValueError("Неизвестное правило. Проверьте spydell mcp-access show.")
    allow = policy.allow.copy()
    allow.pop(target, None)
    deny = policy.deny - {target}
    mode = policy.mode
    if action == "allow":
        entry = REGISTRY[RULES[target]]
        allow[target] = entry.version
        if entry.effect == "write" or target.startswith("resource_edit.update."):
            mode = "custom"
    if action == "deny":
        deny = deny | {target}
    return replace(policy, mode=mode, allow=allow, deny=deny)


def _explain(project, action, target, added):
    if action == "allow" and target in added:
        if target.startswith("resource_edit.update."):
            objects = {
                "task": "существующие задачи",
                "requirement": "требования",
                "qa": "сценарии QA",
            }
            print(
                f"Агент сможет изменять {objects[target.split('.')[-1]]} в этом проекте."
            )
        if len(added) > 1:
            print("Вместе с этим правом станут доступны и другие операции из строки +.")
        command = ["spydell", "--root", str(project.root)]
        if project.planning != project.root:
            command.extend(["--planning-root", str(project.planning)])
        if project.store:
            command.extend(["--store", project.store])
        print("Чтобы отозвать это право после подтверждения, выполните")
        print(shlex.join([*command, "mcp-access", "deny", target]))
    elif action == "allow":
        print(
            "Эта операция уже доступна или ограничена другими правилами. Сверьте список изменений."
        )
    elif action == "mode" and target == "read_only":
        print("Запись через execute будет приостановлена. Явные разрешения сохранятся.")
    print("yes — применить изменения, no — оставить права без изменений.")


def run(root, planning_root, store, action, target=None):
    def resolve_project():
        return Project(root, planning_root, store)

    project = resolve_project()
    policy = load(project)
    print(f"Исходники {str(project.root)!r}")
    print(f"Планирование {str(project.planning)!r}")
    print(f"Хранилище {project.store or 'по умолчанию'}")
    if policy.error:
        raise ValueError(
            "Не удалось прочитать права. Проверьте доступ и целостность файла "
            + f"~/.local/state/spydell/mcp/access/{policy.scope}.json"
        )
    current = _effective(policy)
    if action == "show":
        print(f"Режим {policy.mode}")
        print("Разрешены", _names(current))
        print("Закрыты", _names(RULES.keys() - current))
        print("Явные разрешения", _names(policy.allow))
        print("Запреты", _names(policy.deny))
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Нужно подтверждение владельца в терминале")
    future = _preview(policy, action, target)
    changed = _effective(future)
    print(f"Режим {policy.mode} → {future.mode}")
    print(f"Выбор {action} {target}")
    print("Остаются разрешены", _names(current & changed))
    print("+", _names(changed - current))
    print("-", _names(current - changed))
    _explain(project, action, target, changed - current)
    try:
        confirmed = input("Применить изменения? [yes/no] ").strip().lower() in (
            "yes",
            "да",
        )
    except (EOFError, KeyboardInterrupt):
        confirmed = False
    if not confirmed:
        print("Отменено.")
        return 1
    save(project, policy, future, resolve_project=resolve_project)
    print("Сохранено.")
    return 0
