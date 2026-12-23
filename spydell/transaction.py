"""Recoverable multi-document commits under the project's shared resource lock."""

import base64
import fcntl
import json
import os
import stat
import tempfile

from .question_resources import _regular
from .resource_writer import _atomic, _lock_folder
from .state import StateError

JOURNAL = '.transaction.json'
LIMIT = 16_000_000


def pending(folder):
    path = folder / JOURNAL
    if path.exists() or path.is_symlink():
        raise StateError('Есть незавершённое изменение: сначала выполните transaction_recover')


def _sync(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def commit(root, changes):
    """Apply existing UTF-8 files; caller owns .resources.lock throughout."""
    folder = _lock_folder(root)
    pending(folder)
    if not changes:
        return {'changed': [], 'complete': True}
    rows = []
    for name, old, new in changes:
        path = _regular(root, name)
        if not (name.startswith(('openspec/', 'docs/')) or name == 'README.md') or not name.endswith('.md'):
            raise StateError('Транзакция доступна только для документов проекта')
        if path.read_bytes() != old or not isinstance(new, str):
            raise StateError('Документ изменился во время подготовки')
        rows.append({'path': name, 'before': base64.b64encode(old).decode(),
                     'after': base64.b64encode(new.encode()).decode()})
    if len({r['path'] for r in rows}) != len(rows):
        raise StateError('Повтор документа в транзакции')
    payload = json.dumps({'format': 'spydell-transaction/v1', 'rows': rows}, ensure_ascii=False).encode()
    if len(payload) > LIMIT:
        raise StateError('Транзакция слишком велика')
    file = folder / JOURNAL
    fd, temporary = tempfile.mkstemp(prefix='.transaction-', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        # Publish only a fully written journal; an interrupted preparation has
        # not changed any source file and cannot leave a partial journal.
        # The project lock serializes publishers. Rename keeps a single link
        # even if the process is interrupted immediately after publication.
        os.rename(temporary, file)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    _sync(folder)
    for row in rows:
        path = _regular(root, row['path'])
        before = base64.b64decode(row['before'], validate=True)
        after = base64.b64decode(row['after'], validate=True).decode('utf-8')
        _atomic(path, before, after)
        _sync(path.parent)
    file.unlink()
    _sync(folder)
    return {'changed': [row['path'] for row in rows], 'complete': True}


def recover(project):
    root = project.planning
    folder = _lock_folder(root)
    fd = os.open(folder / '.resources.lock', os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StateError('Недоступная блокировка проекта')
        fcntl.flock(fd, fcntl.LOCK_EX)
        journal = folder / JOURNAL
        if not journal.exists() and not journal.is_symlink():
            return {'recovered': [], 'complete': True}
        if journal.is_symlink() or not journal.is_file() or journal.stat().st_nlink != 1 or journal.stat().st_size > LIMIT:
            raise StateError('Журнал недоступен или неоднозначен')
        try:
            data = json.loads(journal.read_bytes())
            if data.get('format') != 'spydell-transaction/v1' or not isinstance(data.get('rows'), list) or not data['rows']:
                raise ValueError()
            rows = []
            for row in data['rows']:
                name = row['path']
                if not isinstance(name, str) or not (name.startswith(('openspec/', 'docs/')) or name == 'README.md') or not name.endswith('.md'):
                    raise ValueError()
                path = _regular(root, name)
                before = base64.b64decode(row['before'], validate=True)
                after = base64.b64decode(row['after'], validate=True)
                before.decode('utf-8'); after.decode('utf-8')
                actual = path.read_bytes()
                if actual not in (before, after):
                    raise StateError(f'{name} изменён после сбоя; автоматическое восстановление остановлено')
                rows.append((path, actual, before))
            if len({str(p) for p, _, _ in rows}) != len(rows):
                raise ValueError()
        except StateError:
            raise
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise StateError('Некорректный журнал транзакции') from exc
        recovered = []
        for path, actual, before in rows:
            if actual != before:
                _atomic(path, actual, before.decode('utf-8'))
                _sync(path.parent)
                recovered.append(path.relative_to(root).as_posix())
        journal.unlink()
        _sync(folder)
        return {'recovered': recovered, 'complete': True}
    finally:
        os.close(fd)
