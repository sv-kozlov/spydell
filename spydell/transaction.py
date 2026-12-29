"""Recoverable multi-document commits under the project's shared resource lock."""

import base64
from contextlib import contextmanager
import hashlib
import json
import os
import re
import tempfile

from .storage import _atomic, _exchange, _lock_folder, _regular, _sync, project_lock
from .state import StateError
from .workspace import checkout, guard
from .events import PATH as EVENT_PATH, decode as decode_event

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
        guard(root, locked=True)
        yield folder


def _document(root, name, seen, creating=False, *, allow_plan=True):
    plan = allow_plan and isinstance(name, str) and re.fullmatch(
        r'openspec/changes/(?!archive/)[a-zA-Z0-9][a-zA-Z0-9_.-]*/acceptance/testing\.yaml', name)
    event = allow_plan and creating and isinstance(name, str) and EVENT_PATH.fullmatch(name)
    if event and any((p / ".git").exists() for p in (root / name).parents if p != root and root in p.parents):
        raise StateError("Событие внутри другого репозитория")
    if not event and not plan and (creating or not isinstance(name, str) or not name.endswith('.md')
                     or not (name.startswith(('openspec/', 'docs/')) or name == 'README.md')):
        raise StateError('Транзакция доступна только для документов проекта')
    path = root / name
    if creating and not path.exists():
        if path.resolve() != path or path.is_symlink() or not path.parent.is_dir():
            raise StateError('Путь нового плана недоступен')
        identity = name
    else:
        info = _regular(root, name).stat()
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
            or slot.stat().st_size not in (len(before or b""), len(after))
            or slot.read_bytes() not in (before, after)):
        raise StateError(f'Конфликт: сохраните стороннюю версию {slot} отдельно до восстановления')


def _finish(journal, records, *, rollback):
    # Verify the entire set before retiring any displaced file or the journal.
    for path, before, after, slot in records:
        _check_slot(slot, before, after)
        if rollback and before is None and not path.exists() and not path.is_symlink():
            continue
        if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
                or path.read_bytes() != (before if rollback else after)):
            raise StateError(f'Конфликт: {path} изменён, журнал сохранён')
    for _, _, _, slot in records:
        slot.unlink(missing_ok=True)
    _sync(journal.parent)
    journal.unlink()
    _sync(journal.parent)


def _create(path, after, slot):
    with slot.open('xb') as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(after)
        out.flush()
        os.fsync(out.fileno())
    _exchange(slot, path, exclusive=True)
    _sync(path.parent)
    _sync(slot.parent)


def _checksum(content):
    return hashlib.sha256(content).hexdigest() if content is not None else None


def commit_or_rollback(root, changes):
    """As commit, but attempt recovery of this transaction on ordinary write errors."""
    return commit(root, changes, rollback=True)


def commit(root, changes, *, rollback=False, expected_checkout=None):
    """Apply UTF-8 edits and optional creation of a testing plan; caller owns .resources.lock throughout."""
    folder = _lock_folder(root)
    pending(folder)
    if not changes:
        return {'changed': [], 'complete': True}
    rows = []
    seen = set()
    for name, old, new in changes:
        path = _document(root, name, seen, old is None)
        if (path.read_bytes() if path.exists() else None) != old or not isinstance(new, str):
            raise StateError('Документ изменился во время подготовки')
        if EVENT_PATH.fullmatch(name):
            decode_event(name, new.encode())
        rows.append({'path': name, 'before': None if old is None else base64.b64encode(old).decode(),
                     'before_sha256': _checksum(old), 'after_sha256': _checksum(new.encode()),
                     'after': base64.b64encode(new.encode()).decode()})
    guard(root, locked=True, writing=True)
    scope = checkout(root, revision=True)
    if expected_checkout is not None and scope != expected_checkout:
        raise StateError("Ветка или ревизия изменились")
    payload = json.dumps({'format': 'spydell-transaction/v4', 'checkout': scope,
                          'rows': rows}, ensure_ascii=False).encode()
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
    try:
        return _publish(root, folder, file, rows, payload)
    except Exception:
        if rollback:
            _recover_locked(root, folder, expected=payload)
        raise


def _publish(root, folder, file, rows, payload):
    _sync(folder)
    records = []
    digest = hashlib.sha256(payload).hexdigest()
    for i, row in enumerate(rows):
        path = _document(root, row['path'], set(), row['before'] is None)
        before = None if row['before'] is None else base64.b64decode(row['before'], validate=True)
        after = base64.b64decode(row['after'], validate=True)
        slot = _slot(folder, digest, i)
        records.append((path, before, after, slot))
        if before is None:
            _create(path, after, slot)
        else:
            _atomic(path, before, after, slot)
    _finish(file, records, rollback=False)
    return {'changed': [row['path'] for row in rows], 'complete': True}


def recover(project):
    root = project.planning
    with project_lock(root) as folder:
        return _recover_locked(root, folder)


def _recover_locked(root, folder, *, expected=None):
    journal = folder / JOURNAL
    if not journal.exists() and not journal.is_symlink():
        return {'recovered': [], 'complete': True}
    if journal.is_symlink() or not journal.is_file() or journal.stat().st_nlink != 1 or journal.stat().st_size > LIMIT:
        raise StateError('Журнал недоступен или неоднозначен')
    try:
        payload = journal.read_bytes()
        if expected is not None and payload != expected:
            raise StateError('Журнал транзакции изменён, автоматический откат остановлен')
        digest = hashlib.sha256(payload).hexdigest()
        data = json.loads(payload)
        if (not isinstance(data, dict) or data.get('format') not in ('spydell-transaction/v1', 'spydell-transaction/v2', 'spydell-transaction/v3', 'spydell-transaction/v4')
                or not isinstance(data.get('rows'), list) or not data['rows']):
            raise ValueError()
        if data.get('checkout') != checkout(root, revision=True):
            raise StateError('Журнал не привязан к этой рабочей копии, ветке и коммиту. '
                             'Проверьте исходную копию и редакцию до восстановления.')
        rows = []
        seen = set()
        for i, row in enumerate(data['rows']):
            name = row['path']
            current = data['format'] == 'spydell-transaction/v4'
            creating = current and row['before'] is None
            path = _document(root, name, seen, creating, allow_plan=current)
            before = None if creating else base64.b64decode(row['before'], validate=True)
            after = base64.b64decode(row['after'], validate=True)
            if EVENT_PATH.fullmatch(name):
                decode_event(name, after)
            if current and (_checksum(before) != row['before_sha256'] or _checksum(after) != row['after_sha256']):
                raise ValueError()
            if before is not None:
                before.decode('utf-8')
            after.decode('utf-8')
            slot = _slot(folder, digest, i)
            _check_slot(slot, before, after)
            actual = path.read_bytes() if path.exists() else None
            if actual not in (before, after):
                raise StateError(f'{name} изменён после сбоя; автоматическое восстановление остановлено')
            rows.append((path, before, after, slot))
    except StateError:
        raise
    except (ValueError, KeyError, TypeError, UnicodeError) as exc:
        raise StateError('Некорректный журнал транзакции') from exc
    recovered = []
    for path, before, after, slot in rows:
        if (path.read_bytes() if path.exists() else None) != before:
            _check_slot(slot, before, after)
            slot.unlink(missing_ok=True)
            if before is None:
                _exchange(path, slot, exclusive=True)
                _sync(path.parent)
                _sync(slot.parent)
                _check_slot(slot, before, after)
            else:
                _atomic(path, after, before, slot)
            recovered.append(path.relative_to(root).as_posix())
    _finish(journal, rows, rollback=True)
    return {'recovered': recovered, 'complete': True}
