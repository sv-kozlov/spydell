"""Interactive operator interface, separate from the MCP server."""

import shlex
import sys

from .mcp_access import RULES, effective, load, preview, save
from .state import Project


def _names(names):
    return ", ".join(sorted(names)) or "—"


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
    elif action == "mode" and target == "full":
        print("Полный доступ к операциям execute действует только в этом проекте во всех сессиях до отзыва.")
        print("Новые операции тоже будут доступны. Явные запреты и условия запуска тестов сохраняются.")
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
    current = effective(policy)
    if action == "show":
        print(f"Режим {policy.mode}")
        print("Разрешены", _names(current))
        print("Закрыты", _names(RULES.keys() - current))
        print("Явные разрешения", _names(policy.allow))
        print("Запреты", _names(policy.deny))
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Нужно подтверждение владельца в терминале")
    future = preview(policy, action, target)
    changed = effective(future)
    print(f"Режим {policy.mode} → {future.mode}")
    print(f"Выбор {action} {target}")
    if future.deny:
        print("Явные запреты после изменения", _names(future.deny))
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
