"""Offer the planning skill in OpenSpec workspaces without reading project content."""

import json
from pathlib import Path


def hint(cwd):
    if any((root / "openspec/changes").is_dir() for root in (cwd, *cwd.parents)):
        return {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": (
                    "Для планирования рабочего цикла, выбора приоритетов или следующей задачи "
                    "по существующим пакетам OpenSpec сразу используй навык spydell:spydell-plan "
                    "и выполни указанный в нём вызов утилиты до обзора файлов."
                ),
            }
        }


if __name__ == "__main__":
    if result := hint(Path.cwd()):
        print(json.dumps(result, ensure_ascii=False))
