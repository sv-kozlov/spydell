"""Recoverable multi-document commits under the project's shared resource lock."""

import base64
from contextlib import contextmanager
import hashlib
import json
import os
import tempfile

from .storage import _atomic, _lock_folder, _regular, _sync, project_lock
from .state import StateError

JOURNAL = '.transaction.json'
LIMIT = 16_000_000


def pending(folder):
    path = folder / JOURNAL
    if path.exists() or path.is_symlink():
        raise StateError('Есть незавершённое изменение: сначала выполните transaction_recover')


@contextmanager
def writing(root):
    with project_lock(root) as folder:
        pending(folder)
        yield folder


def _document(root, name, seen):
    if (not isinstance(name, str) or not name.endswith('.md')
            or not (name.startswith(('openspec/', 'docs/')) or name == 'README.md')):
        raise StateError('Транзакция доступна только для документов проекта')
    path = _regular(root, name)
    info = path.stat()
    identity = (info.st_dev, info.st_ino)
    if identity in seen:
        raise StateError('Повтор документа в транзакции')
    seen.add(identity)
    return path


def _slot(folder, digest, index):
    # Derive reserved names from the journal, never trust paths supplied by its rows.
    return folder / f'.transaction-{digest}-{index}'


def _check_slot(slot, before, after):
    if not slot.exists() and not slot.is_symlink():
        return
    if (slot.is_symlink() or not slot.is_file() or slot.stat().st_nlink != 1
            or slot.stat().st_size not in (len(before), len(after))
            or slot.read_bytes() not in (before, after)):
        raise StateError(f'Конфликт: сохраните стороннюю версию {slot} отдельно до восстановления')


def _finish(journal, records, *, rollback):
    # Verify the entire set before retiring any displaced file or the journal.
    for path, before, after, slot in records:
        _check_slot(slot, before, after)
        if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
                or path.read_bytes() != (before if rollback else after)):
            raise StateError(f'Конфликт: {path} изменён, журнал сохранён')
    for _, _, _, slot in records:
        slot.unlink(missing_ok=True)
    _sync(journal.parent)
    journal.unlink()
    _sync(journal.parent)


def commit(root, changes):
    """Apply existing UTF-8 files; caller owns .resources.lock throughout."""
    folder = _lock_folder(root)
    pending(folder)
    if not changes:
        return {'changed': [], 'complete': True}
    rows = []
    seen = set()
    for name, old, new in changes:
        path = _document(root, name, seen)
        if path.read_bytes() != old or not isinstance(new, str):
            raise StateError('Документ изменился во время подготовки')
        rows.append({'path': name, 'before': base64.b64encode(old).decode(),
                     'after': base64.b64encode(new.encode()).decode()})
    payload = json.dumps({'format': 'spydell-transaction/v2', 'rows': rows}, ensure_ascii=False).encode()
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
    records = []
    digest = hashlib.sha256(payload).hexdigest()
    for i, row in enumerate(rows):
        path = _regular(root, row['path'])
        before = base64.b64decode(row['before'], validate=True)
        after = base64.b64decode(row['after'], validate=True)
        slot = _slot(folder, digest, i)
        records.append((path, before, after, slot))
        _atomic(path, before, after, slot)
    _finish(file, records, rollback=False)
    return {'changed': [row['path'] for row in rows], 'complete': True}


def recover(project):
    root = project.planning
    with project_lock(root) as folder:
        journal = folder / JOURNAL
        if not journal.exists() and not journal.is_symlink():
            return {'recovered': [], 'complete': True}
        if journal.is_symlink() or not journal.is_file() or journal.stat().st_nlink != 1 or journal.stat().st_size > LIMIT:
            raise StateError('Журнал недоступен или неоднозначен')
        try:
            payload = journal.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            data = json.loads(payload)
            if (not isinstance(data, dict) or data.get('format') not in ('spydell-transaction/v1', 'spydell-transaction/v2')
                    or not isinstance(data.get('rows'), list) or not data['rows']):
                raise ValueError()
            rows = []
            seen = set()
            for i, row in enumerate(data['rows']):
                name = row['path']
                path = _document(root, name, seen)
                before = base64.b64decode(row['before'], validate=True)
                after = base64.b64decode(row['after'], validate=True)
                before.decode('utf-8'); after.decode('utf-8')
                slot = _slot(folder, digest, i)
                _check_slot(slot, before, after)
                actual = path.read_bytes()
                if actual not in (before, after):
                    raise StateError(f'{name} изменён после сбоя; автоматическое восстановление остановлено')
                rows.append((path, before, after, slot))
        except StateError:
            raise
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise StateError('Некорректный журнал транзакции') from exc
        recovered = []
        for path, before, after, slot in rows:
            if path.read_bytes() != before:
                _check_slot(slot, before, after)
                slot.unlink(missing_ok=True)
                _atomic(path, after, before, slot)
                recovered.append(path.relative_to(root).as_posix())
        _finish(journal, rows, rollback=True)
        return {'recovered': recovered, 'complete': True}
