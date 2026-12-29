"""Event documents in the selected checkout or one Git tree."""
import re

from . import events, transaction
from .document_paths import safe
from .git_documents import tree
from .state import StateError

BASE = "docs/.spydell"


def event_path(path):
    return bool(re.fullmatch(r"docs/\.spydell/[^/]+/history/.*\.ya?ml", path))


def local(root, initiative=None):
    """Scan only this worktree. No glob through a symlink."""
    folder = root / BASE
    transaction.pending(folder)
    if folder.resolve() != folder:
        raise StateError("Недоступен журнал проекта")
    result = {}
    if not folder.exists():
        return result
    for topic in sorted(folder.iterdir()):
        if initiative and topic.name != initiative:
            continue
        if topic.is_symlink():
            raise StateError("Ссылка вместо каталога инициативы")
        path = topic / "history"
        if path.is_symlink():
            raise StateError("Ссылка вместо каталога журнала")
        if not path.is_dir():
            continue
        for file in sorted(path.iterdir()):
            name = file.relative_to(root).as_posix()
            if file.is_dir() or file.is_symlink():
                raise StateError("Недоступный путь события")
            if not event_path(name):
                continue
            if (not safe(root, name) or file.stat().st_size > events.MAX_BYTES
                    or len(result) >= 10000):
                raise StateError("Недоступный файл или превышен лимит журнала")
            result[name] = file.read_text(encoding="utf-8")
    return result


def read_tree(root, sha):
    return tree(root, sha, event_path, BASE, limit=32_000_000)


def records(documents):
    result = {}
    for path, data in documents.items():
        event = events.decode(path, data.encode())
        if event["id"] in result:
            raise StateError("Повтор ID события в разных инициативах")
        result[event["id"]] = event
    return result
