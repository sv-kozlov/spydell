"""Initialize a small, source-linked project index without inventing decisions."""

import fcntl
import json
import os
import re
import stat
import tempfile
import tomllib
import unicodedata
from pathlib import Path

from . import discovery
from .resource_writer import _lock_folder
from .state import StateError


def _project_name(root, issues):
    for name in ('pyproject.toml', 'package.json'):
        path = root / name
        if path.is_symlink():
            issues.append(f'Источник имени не прочитан: {name} — символическая ссылка')
            continue
        if not path.is_file():
            continue
        try:
            with path.open('rb') as source:
                value = tomllib.load(source).get('project', {}).get('name') if name.endswith('.toml') else json.load(source).get('name')
            if isinstance(value, str) and value.strip():
                clean = re.sub(r'[^\w .-]', ' ', value, flags=re.UNICODE).strip()
                if clean:
                    return clean[:100], name
        except (OSError, ValueError, TypeError, AttributeError):
            issues.append(f'Не удалось прочитать имя из {name}')
    readme = root / 'README.md'
    if readme.is_file() and not readme.is_symlink() and readme.stat().st_nlink == 1 and readme.stat().st_size <= 1_000_000:
        try:
            for line in readme.read_text(encoding='utf-8').splitlines()[:100]:
                if match := re.fullmatch(r'#\s+([^#\r\n]+)', line.strip()):
                    clean = re.sub(r'[^\w .-]', ' ', match[1], flags=re.UNICODE).strip()
                    if clean:
                        return clean[:100], 'README.md'
        except (OSError, ValueError):
            issues.append('Не удалось прочитать имя из README.md')
    name = re.sub(r'[^\w .-]', ' ', root.name, flags=re.UNICODE).strip()
    return (name[:100] or 'Project'), None


def _slug(name):
    ascii_name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().casefold()
    return re.sub(r'[^a-z0-9]+', '-', ascii_name).strip('-')[:60] or 'project'


def _source(root, path, issues):
    target = root / path
    if target.is_symlink() or target.resolve() != target:
        if target.exists() or target.is_symlink():
            issues.append(f'Источник не прочитан: {path} — неоднозначный путь')
        return False
    if not target.is_file():
        return False
    if target.stat().st_nlink != 1:
        issues.append(f'Источник не прочитан: {path} — несколько жёстких ссылок')
        return False
    return True


def _create(path, text):
    """Publish a complete file exclusively; never replace existing content."""
    fd, temporary = tempfile.mkstemp(prefix='.init-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(text.encode('utf-8'))
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(temporary, path, follow_symlinks=False)
        except FileExistsError:
            return False
        return True
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _link(from_dir, root, name, label, relation='nav'):
    path = os.path.relpath(root / name, from_dir).replace(os.sep, '/')
    return f'[{label}](<{path}> "spydell:{relation}")'


def initialize(project):
    """Create missing index and map once; the user's documents stay authoritative."""
    root = project.planning
    _check_layout(root)
    folder = _lock_folder(root)
    fd = os.open(folder / '.resources.lock', os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StateError('Недоступная блокировка проекта')
        fcntl.flock(fd, fcntl.LOCK_EX)
        from .transaction import pending
        pending(folder)
        return _create_maps(project, folder)
    finally:
        os.close(fd)


def _check_layout(root):
    alternatives = ['.spydell', 'doc/.spydell']
    conflicts = [name for name in alternatives if (root / name).exists() or (root / name).is_symlink()]
    for name in ('docs/spydell', 'doc/spydell', 'spydell'):
        candidate = root / name
        if candidate.is_symlink() or (candidate.is_dir() and
                ((candidate / 'map.md').exists() or any(candidate.glob('*/map.md')))):
            conflicts.append(name)
    if conflicts:
        raise StateError('Найдены другие каталоги Spydell; сохраните существующий комплект и сначала разберите расположение: ' + ', '.join(conflicts))


def initialize_missing_locked(project, folder):
    """Caller holds the project lock and has validated the requested change."""
    from .resource_writer import _needs_initialization
    if _needs_initialization(project.planning):
        _check_layout(project.planning)
        return _create_maps(project, folder)
    return None


def _create_maps(project, folder):
    root = project.planning
    issues, created = [], []
    name, name_source = _project_name(root, issues)
    product = root / 'docs/product-map.md'
    if product.is_symlink() or (product.exists() and (not product.is_file() or product.stat().st_nlink != 1)):
        raise StateError('Карта проекта недоступна или неоднозначна')
    sources = []
    for path, label in [('README.md', 'Описание проекта'), ('AGENTS.md', 'Правила проекта'),
                        ('docs/PROGRESS.md', 'Состояние проекта'),
                        ('openspec/config.yaml', 'Настройки OpenSpec'), ('openspec/config.yml', 'Настройки OpenSpec')]:
        if _source(root, path, issues):
            sources.append((path, label))
    if name_source and all(path != name_source for path, _ in sources):
        sources.append((name_source, 'Имя проекта'))
    goal = discovery.project_goal(root)
    if goal['status'] == 'conflict':
        issues.append('Найдены разные явные цели проекта; требуется сверка источников')
    if not product.exists():
        body = f'# {name}\n\n## Источники\n\n'
        body += '\n'.join('- ' + _link(product.parent, root, path, label,
                                         'rule' if path == 'AGENTS.md' else 'nav') for path, label in sources)
        if not sources:
            body += 'Источники проекта пока не найдены.'
        body += '\n\n## Цель и ограничения\n\nПодтверждение цели и ограничений не проверено; уточнить важные пробелы по источникам проекта.\n'
        if _create(product, body):
            created.append('docs/product-map.md')
    if not _source(root, 'docs/product-map.md', issues):
        raise StateError('Карта проекта недоступна после инициализации')
    if product.stat().st_size == 0:
        issues.append('Существующая карта проекта пуста; она сохранена без изменений')
    maps, ambiguous_maps = [], False
    for child in sorted(folder.iterdir()):
        if child.is_symlink():
            issues.append(f'Каталог пропущен: {child.relative_to(root)} — символическая ссылка')
            ambiguous_maps = True
            continue
        if child.is_dir() and _source(root, (child / 'map.md').relative_to(root).as_posix(), issues):
            maps.append((child / 'map.md').relative_to(root).as_posix())
            if (child / 'map.md').stat().st_size == 0:
                issues.append(f'Существующая карта пуста: {maps[-1]}')
    if not maps:
        if ambiguous_maps:
            raise StateError('Неясно, есть ли карта в символической ссылке; второй комплект не создан')
        slug = _slug(name)
        directory = folder / slug
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise StateError('Путь карты занят или неоднозначен')
        directory.mkdir(exist_ok=True)
        if directory.resolve() != directory:
            raise StateError('Путь карты неоднозначен')
        map_path = directory / 'map.md'
        proposals = []
        changes = root / 'openspec/changes'
        if changes.is_dir() and changes.resolve() == changes:
            for change in sorted(changes.iterdir()):
                if change.name == 'archive' or not change.is_dir() or change.is_symlink():
                    continue
                if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', change.name):
                    issues.append(f'Предложение пропущено: неоднозначное имя {change.name}')
                    continue
                rel = (change / 'proposal.md').relative_to(root).as_posix()
                if _source(root, rel, issues):
                    proposals.append((rel, change.name))
        shown = proposals[:30]
        if len(proposals) > len(shown):
            issues.append(f'В карте показаны первые {len(shown)} из {len(proposals)} предложений OpenSpec')
        purpose = {'declared': 'Цель указана в проектных источниках; подтверждение человека не проверено.',
                   'conflict': 'В источниках найдены разные цели; требуется сверка.',
                   'missing': 'Цель не обнаружена в проверенных источниках; уточнить важные пробелы с владельцем.'}[goal['status']]
        body = (f'# {name}\n\n## Назначение\n\n{purpose}\n\n## Состояние\n\n'
                'Начальная карта; фактическое состояние и принятые решения нужно проверить по источникам.\n\n'
                '## Артефакты\n\n- ' + _link(directory, root, 'docs/product-map.md', 'Карта проекта') + '\n')
        body += ''.join('- ' + _link(directory, root, path, 'Предложение ' + label) + '\n' for path, label in shown)
        body += ('\n## Принятые решения\n\nРешения не перенесены; исходные документы остаются источником.\n'
                 '\n## Открытый фронтир\n\n'
                 '\n## Ещё не определено\n\nПодтверждение цели, результата и ограничений.\n'
                 '\n## Следующий шаг\n\nСверить источники и обсудить с владельцем важные неизвестные.\n')
        if _create(map_path, body):
            created.append(map_path.relative_to(root).as_posix())
        if not _source(root, map_path.relative_to(root).as_posix(), issues):
            raise StateError('Карта недоступна после инициализации')
        maps.append(map_path.relative_to(root).as_posix())
    return {'created': created, 'product_map': 'docs/product-map.md', 'maps': maps,
            'project_name': name, 'goal': goal, 'sources': [path for path, _ in sources],
            'planning_root': str(root), 'project_root': str(project.root),
            'lock': 'docs/.spydell/.resources.lock',
            'next': ('Сверить найденные цели и уточнить противоречие с владельцем.'
                     if goal['status'] == 'conflict' else
                     'Сверить источники и имеющееся подтверждение; уточнить важные пробелы у владельца.'),
            'issues': issues, 'complete': not issues, 'confirmation': 'unknown'}
