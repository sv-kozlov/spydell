"""Read the same bounded history for bundle diagnostics and writes."""

from .state import StateError
from .storage import _markdown_files, _regular

BUNDLE_LIMIT = 30


def history(root, change=None, resources=()):
    for folder in (root / 'openspec', root / 'docs'):
        if folder.is_symlink():
            raise StateError(f'Ссылка в истории: {folder}')
    paths = _markdown_files(root, root / 'openspec')
    # The writer creates docs/ for its lock. A preview must leave it absent.
    if change is not None or (root / 'docs').exists():
        paths.extend(_markdown_files(root, root / 'docs'))
    if change is not None:
        metadata = root / 'openspec/changes' / change / '.openspec.yaml'
        if metadata.exists() or metadata.is_symlink():
            paths.append(_regular(root, metadata.relative_to(root).as_posix()))
    for config in ('openspec/config.yaml', 'openspec/config.yml'):
        path = root / config
        if path.exists() or path.is_symlink():
            paths.append(_regular(root, config))
    schema_dir = root / 'openspec/schemas'
    if schema_dir.is_dir():
        for schema in schema_dir.glob('*/schema.yaml'):
            paths.append(_regular(root, schema.relative_to(root).as_posix()))
    for resource in resources:
        for ref in resource.get('references', []):
            target = ref.get('target', '') if isinstance(ref, dict) else ''
            if isinstance(target, str) and target and not target.startswith(('@', 'https://', 'http://')):
                paths.append(_regular(root, target.split('#', 1)[0]))
    paths = sorted(set(paths))
    if len(paths) > 20000 or sum(p.stat().st_size for p in paths) > 64_000_000:
        raise StateError('История проекта слишком велика для набора')
    return paths


def preflight(root):
    """Check only the shared history. The writer validates the actual request under lock."""
    result = dict(max_resources=BUNDLE_LIMIT, max_matrix_rows=BUNDLE_LIMIT)
    try:
        history(root)
    except (StateError, OSError) as exc:
        return dict(result, status="problem", reason=str(exc))
    return dict(result, status="ok")
