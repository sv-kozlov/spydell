"""Git policy for the planning checkout. Never stage files or edit Git metadata."""

import json
import os
import tempfile
from pathlib import Path

from .state import StateError, _git, _repository
from .storage import _atomic, _exchange, _matches, _regular, _sync, project_lock

from . import dashboard_cache

BASE = 'docs/.spydell'
MARKER = BASE + '/.worktree.json'
LOCAL = (BASE + '/.resources.lock', BASE + '/.transaction.json', BASE + '/.transaction-*', MARKER)
QA_EVIDENCE = 'docs/qa/evidence/'
GENERATED = (BASE + '/*/dashboard.html', BASE + '/*/dashboard.json', QA_EVIDENCE)
SHARED = ('.gitignore', 'docs/product-map.md', BASE + '/**')


def _local(name):
    return name in LOCAL or (name.startswith(BASE + '/.transaction-') and '/' not in name[len(BASE)+1:])


def checkout(root, *, revision=False):
    if not _repository(root):
        return None
    ref = _git(root, 'symbolic-ref', '--quiet', 'HEAD', allowed=(0, 1)).strip()
    result = dict(root=str(root), ref=ref)
    if revision or not ref:
        result['head'] = _git(root, 'rev-parse', '--verify', '--quiet', 'HEAD', allowed=(0, 1)).strip()
    return result


def _managed(root):
    path = root / '.gitignore'
    return (path.is_file() and not path.is_symlink() and path.resolve() == path
            and os.fsencode('/' + MARKER) in path.read_bytes().splitlines()
            and _repository(root) is not None)


def _check_local(root):
    tracked = _git(root, 'ls-files', '-z', '--', *LOCAL).split('\0')
    for name in tracked:
        if _local(name):
            raise StateError(f'Git уже отслеживает локальный файл {name}. Проверьте индекс Git.')


def _expired(root, outputs, previous, current):
    """Return only intact ignored pairs produced in this checkout, never tracked paths."""
    expired = []
    for folder in sorted({p.parent for p in outputs}):
        names = [folder / name for name in dashboard_cache.OUTPUTS]
        if not all(name in outputs for name in names):
            raise StateError(f'Неполный локальный дашборд: {next(p for p in names if p in outputs)}')
        files = [_regular(root, name.as_posix()) for name in names]
        records = [(p, p.read_bytes(), p.stat()) for p in files]
        html, data = [body for _, body, _ in records]
        if dashboard_cache.verified_revision(root / folder, current, html, data):
            continue
        revision = dashboard_cache.verified_revision(root / folder, previous, html, data)
        if not revision or _git(root, '--literal-pathspecs', 'ls-files', '-z', '--', *map(str, names)):
            raise StateError(f'Не подтверждено происхождение или изменён дашборд: {folder}/dashboard.html и dashboard.json')
        # A detached commit can disappear. Verify that the original inputs still exist.
        if not _git(root, '--literal-pathspecs', 'ls-tree', '-z', revision, '--',
                    str(folder / 'map.md'), str(folder / 'roadmap.md')):
            raise StateError(f'Нет сохранённых исходников дашборда: {folder}')
        expired.extend(records)
    return expired


def _discard(root, current, records):
    """Move exclusively, recheck displaced files and restore the whole set on conflict."""
    if not records:
        return
    moved = []
    try:
        for path, body, info in records:
            if path.resolve() != path or not _matches(path, body, info):
                raise StateError(f'Дашборд изменился во время проверки: {path}')
            slot = root / BASE / ('.transaction-' + os.urandom(16).hex())
            _exchange(path, slot, exclusive=True)
            moved.append((path, slot, body, info))
        if (checkout(root) != current or _git(root, '--literal-pathspecs', 'ls-files', '-z', '--',
                *(str(p.relative_to(root)) for p, _, _ in records))
                or any(not _matches(slot, body, info) for _, slot, body, info in moved)):
            raise StateError('При очистке дашборда изменились файлы или рабочая копия.')
    except BaseException:
        conflicts = []
        for path, slot, _, _ in reversed(moved):
            try:
                _exchange(slot, path, exclusive=True)
            except OSError:
                conflicts.append(str(slot))
        if conflicts:
            raise StateError('Сохранены конфликтующие файлы: ' + ', '.join(conflicts))
        raise
    for _, slot, _, _ in moved:
        slot.unlink()
    _sync(root / BASE)


def _clean_transition(root, previous, current):
    """Only uncommitted state can follow a switch. Never touch the documents."""
    journal = root / LOCAL[1]
    if journal.exists() or journal.is_symlink():
        raise StateError('Остался журнал .transaction.json. Выполните transaction_recover в исходной ветке.')
    changed = _git(root, 'status', '--porcelain=v1', '-z', '--no-renames',
                   '--untracked-files=all', '--ignored=traditional', '--',
                   BASE, 'docs/product-map.md', 'openspec/changes', 'openspec/specs')
    prefix = root.relative_to(_repository(root))
    dashboards = set()
    for row in changed.split('\0'):
        if not row:
            continue
        path = Path(row[3:]).relative_to(prefix).as_posix()
        if path in (LOCAL[0], MARKER) and row.startswith(('!! ', '?? ')):
            continue
        if row.startswith('!! ') and (path.endswith(('/.DS_Store', '.pyc')) or '/__pycache__/' in path):
            continue
        relative = Path(path)
        if (row.startswith('!! ') and relative.parent.parent == Path(BASE)
                and relative.name in dashboard_cache.OUTPUTS):
            dashboards.add(relative)
            continue
        raise StateError(f'Неясно, к какой ветке относятся изменения: {path}. '
                         'Сохраните их в исходной ветке или отдельно и повторите команду.')
    return _expired(root, dashboards, previous, current)


def guard(root, *, locked=False, writing=False, preview=False):
    """Bind clean checkouts on demand and retire verified local dashboard files."""
    raw = _read(root, MARKER)
    if raw is None:
        # A local ignore file alone may predate the first Git commit.
        if not _managed(root) or not _git(root, 'ls-files', '--', '.gitignore'):
            return None
    previous = json.loads(raw) if raw is not None else None
    current = checkout(root)
    if not current or (raw is not None and
                       (not isinstance(previous, dict) or previous.get('root') != str(root))):
        raise StateError('Метка docs/.spydell относится к другой рабочей копии. Проверьте происхождение документов.')
    if previous == current:
        return current
    if not locked and not preview:
        with project_lock(root):
            return guard(root, locked=True, writing=writing)
    _check_local(root)
    expired = _clean_transition(root, previous, current)
    if not _managed(root):
        if writing:
            raise StateError('В ветке нет правил Spydell. Сначала настройте .gitignore через spydell init.')
        return current
    probes = [name.replace('*', 'probe') for name in LOCAL]
    ignored = _git(root, 'check-ignore', '-z', '--stdin',
                   data=os.fsencode('\0'.join(probes) + '\0'), allowed=(0, 1)).split('\0')
    if not set(probes).issubset(ignored):
        raise StateError('Конфликт правил .gitignore для локальных файлов Spydell.')
    if checkout(root) != current:
        raise StateError('Рабочая копия изменилась во время проверки. Повторите команду.')
    if not preview:
        _discard(root, current, expired)
        publish(root / MARKER, raw, json.dumps(current).encode(), root / BASE)
    return current


def publish(path, old, updated, folder):
    """Use the same checked exchange as document writers. Retain conflicting edits."""
    if old == updated:
        return 'unchanged'
    if old is not None:
        slot = folder / ('.transaction-' + os.urandom(16).hex())
        _atomic(path, old, updated, slot)
        slot.unlink()
        _sync(folder)
        return 'updated'
    fd, temporary = tempfile.mkstemp(prefix='.transaction-', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(updated)
            out.flush()
            os.fsync(out.fileno())
        os.link(temporary, path, follow_symlinks=False)
        _sync(path.parent)
        return 'created'
    finally:
        os.unlink(temporary)


def _read(root, name):
    path = root / name
    if path.is_symlink() or path.exists():
        return _regular(root, name).read_bytes()
    return None


def configure(root, folder, slug):
    current = checkout(root)
    if current:
        _check_local(root)
    old = _read(root, '.gitignore')
    content = old or b''
    if b'\x00' in content:
        raise StateError('Проверьте кодировку .gitignore')
    lines = content.splitlines()
    rules = [os.fsencode('/' + name) for name in LOCAL + GENERATED]
    missing = [rule for rule in rules if rule not in lines]
    if missing:
        newline = b'\r\n' if b'\r\n' in content else b'\n'
        if content and not content.endswith(b'\n'):
            content += newline
        content += newline.join(missing) + newline
    status = publish(root / '.gitignore', old, content, folder)
    if current:
        probes = [p.replace('*', 'probe') for p in LOCAL] + [QA_EVIDENCE + 'probe/screen.png']
        names = probes + ['.gitignore', 'docs/product-map.md', f'{BASE}/{slug}/map.md']
        names.extend(p.relative_to(root).as_posix() for p in folder.glob('*/map.md')
                     if not p.is_symlink() and not p.parent.is_symlink())
        ignored = _git(root, 'check-ignore', '--no-index', '-z', '--stdin',
                       data=os.fsencode('\0'.join(names) + '\0'), allowed=(0, 1)).split('\0')
        for name in names:
            if (name in ignored) != (name in probes):
                raise StateError(f'Конфликт правил .gitignore для {name}. Проверьте правила Git.')
        publish(root / MARKER, _read(root, MARKER), json.dumps(current).encode(), folder)
    return dict(gitignore=status, shared=list(SHARED), local=list(LOCAL),
                generated=list(GENERATED), git=bool(current))
