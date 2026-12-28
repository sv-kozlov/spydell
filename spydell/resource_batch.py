"""Read or preview existing resources in one OpenSpec change and apply a reviewed batch."""

from contextlib import nullcontext
import difflib
import json

from . import resource_editor as editor
from .bundle_history import BUNDLE_LIMIT
from .state import StateError
from .storage import _regular
from .transaction import commit_or_rollback, pending, writing
from .workspace import BASE, checkout, guard


def _plan(project, change, resources):
    originals, edits, results = {}, {}, []
    for index, resource in enumerate(resources):
        try:
            root, path, name, *_ = editor._validate_path(project, change, resource)
            if resource['mode'] != resources[0]['mode']:
                raise StateError('Для всех записей нужен один mode')
            if name != path.relative_to(root).as_posix():
                raise StateError('path должен быть нормализован')
            if name not in originals:
                originals[name] = path.read_bytes().decode('utf-8')
                edits[name] = {}
            start, end, text, row = editor.prepare(root, resource, path, originals[name])
            if start in edits[name]:
                raise StateError('Повтор id одной записи')
            edits[name][start] = (end, text)
            results.append(row)
        except (ValueError, OSError) as exc:
            code = resource.get('id', '?') if isinstance(resource, dict) else '?'
            field = 'revision: ' if isinstance(exc, editor.RevisionError) else ''
            raise StateError(f'resources[{index}] id={code}: {field}{exc}') from exc
    changes = []
    for name, document in originals.items():
        lines = document.splitlines(keepends=True)
        for start, (end, text) in sorted(edits[name].items(), reverse=True):
            lines[start:end] = [text]
        updated = ''.join(lines)
        if updated != document:
            changes.append((name, document.encode(), updated))
    if any('dependencies' in resource for resource in resources):
        editor.validate_dependencies(project.planning, change, {
            project.planning / name: updated for name, _, updated in changes})
    return originals, changes, results


def run(project, args, *, apply=False):
    """Read or preview a list of resources. Apply only the reviewed revision under the project lock."""
    change, resources = args.get('change'), args.get('resources')
    if not isinstance(change, str) or not isinstance(resources, list) or not 1 <= len(resources) <= BUNDLE_LIMIT:
        raise StateError(f'Нужны change и от 1 до {BUNDLE_LIMIT} записей resources')
    if set(args) != ({'change', 'resources', 'expected'} if apply else {'change', 'resources'}):
        raise StateError('Проверьте поля запроса. Для записи нужна редакция expected')
    root = project.planning
    with writing(root) if apply else nullcontext(root / BASE) as folder:
        if not apply:
            guard(root, preview=True)
            pending(folder)
        scope = checkout(root, revision=True)
        originals, changes, rows = _plan(project, change, resources)
        diff = ''.join(line for name, before, after in changes for line in difflib.unified_diff(
            before.decode().splitlines(True), after.splitlines(True), f'a/{name}', f'b/{name}'))
        revision = editor._revision(json.dumps([
            str(root), scope, change, resources,
            {name: editor._revision(doc) for name, doc in originals.items()}, diff,
        ], sort_keys=True))
        pending(folder)
        if checkout(root, revision=True) != scope or any(
                _regular(root, name).read_bytes() != doc.encode() for name, doc in originals.items()):
            raise StateError('Документы изменились во время проверки, повторите просмотр')
        result = {'resources': rows, 'complete': all(row['complete'] for row in rows),
                  'applied': apply, 'changed': [name for name, _, _ in changes], 'diff': diff, 'revision': revision}
        if apply:
            if args['expected'] != revision or not all(item['mode'] == 'update' for item in resources):
                raise StateError('Для записи нужна актуальная редакция expected из просмотра update')
            if changes:
                from .initialize import initialize_missing_locked
                initialization = initialize_missing_locked(project, folder)
                if initialization:
                    result['initialization'] = initialization
                commit_or_rollback(root, changes)
        return result
