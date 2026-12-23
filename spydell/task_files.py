"""Resolve supported task tracking patterns in a change without following links."""

import os
from pathlib import Path
import yaml

from .question_resources import _regular
from .state import StateError, identifier


def files(root, change, directory=None):
    identifier(change)
    base = directory or root / 'openspec/changes' / change
    if not base.is_dir() or base.resolve() != base:
        raise StateError('Пакет недоступен или неоднозначен')
    metadata = base / '.openspec.yaml'
    pattern = 'tasks.md'
    config = root / 'openspec/config.yaml'
    if not config.exists() and not config.is_symlink():
        config = root / 'openspec/config.yml'
    if metadata.exists() or metadata.is_symlink() or config.exists() or config.is_symlink():
        try:
            data = {}
            if config.exists() or config.is_symlink():
                path = _regular(root, config.relative_to(root).as_posix())
                data = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
            if metadata.exists() or metadata.is_symlink():
                path = _regular(root, metadata.relative_to(root).as_posix())
                local = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
                if 'schema' in local:
                    data = {**data, 'schema':local['schema']}
            schema = data.get('schema')
            if schema and schema not in ('spec-driven',):
                identifier(schema)
                schema_path = root / 'openspec/schemas' / schema / 'schema.yaml'
                if not schema_path.exists():
                    user = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
                    schema_path = user / 'openspec/schemas' / schema / 'schema.yaml'
                    if not schema_path.is_file() or schema_path.is_symlink():
                        raise StateError('Схема OpenSpec недоступна')
                else:
                    schema_path = _regular(root, schema_path.relative_to(root).as_posix())
                definition = yaml.safe_load(schema_path.read_text(encoding='utf-8'))
                apply = definition.get('apply', {})
                if isinstance(apply, dict) and 'tracks' not in apply:
                    # An untracked tasks.md is ordinary content, including its checkboxes.
                    return []
                pattern = apply['tracks']
                if pattern == '**/tasks.md' and not any(row.get('id') == 'tasks' and row.get('generates') == pattern
                                                        for row in definition.get('artifacts', [])):
                    raise StateError('Для нескольких файлов tasks.generates должен совпадать с apply.tracks')
        except (yaml.YAMLError, KeyError, TypeError, AttributeError) as exc:
            raise StateError('Нельзя определить отслеживаемые файлы задач') from exc
    if pattern == 'tasks.md':
        candidate = base / 'tasks.md'
        names = [candidate] if candidate.exists() or candidate.is_symlink() else []
    elif pattern == '**/tasks.md':
        from .question_resources import _markdown_files
        names = [p for p in _markdown_files(root, base) if p.name == 'tasks.md']
    else:
        raise StateError('Поддерживаются tracks: tasks.md и **/tasks.md')
    return [_regular(root, p.relative_to(root).as_posix()) for p in names]
