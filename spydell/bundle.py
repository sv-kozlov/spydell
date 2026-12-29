"""Prepare related resources in an isolated copy and commit their files together."""

import copy
import hashlib
import json
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import links, trace
from .bundle_history import BUNDLE_LIMIT, history
from .storage import _markdown_files, _regular
from .resource_writer import MARK, write
from .state import Project, StateError, identifier
from .transaction import commit, writing


def _reference(value, outputs, field):
    if isinstance(value, str) and re.fullmatch(r'@[0-9]+', value):
        index = int(value[1:])
        if index >= len(outputs):
            raise StateError('Ссылка на будущую или отсутствующую запись набора')
        return outputs[index][field]
    return value


def _existing(root, change, resource, source_root, originals):
    """Find the original request after an earlier result was moved."""
    key = hashlib.sha256(json.dumps([change, resource], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    base = root / 'openspec/changes' / change
    found = [(path, marker[2]) for path in _markdown_files(root, base)
             for marker in MARK.finditer(path.read_text(encoding='utf-8')) if marker[1] == key]
    if len(found) > 1:
        raise StateError('Повтор служебной метки ресурса')
    if not found:
        return None
    path, code = found[0]
    relative = path.relative_to(root).as_posix()
    anchor = f"{resource['kind']}-{code.lower().replace('.', '-')}"
    document = path.read_text(encoding='utf-8')
    if not links.address(relative, document, list(links.parse(relative, document)), anchor):
        raise StateError('Записанный ресурс потерял свой однозначный адрес')
    from .resource_editor import _locate
    start, end, rows = _locate(path, resource['kind'], code)
    from .domain import scenario_id
    ids = [scenario_id(line.partition(":")[2].strip()) for line in rows[start:end]
           if line.startswith("#### Scenario:")]
    external = False
    for ref in links.occurrences(''.join(rows[start:end])):
        url = urlsplit(ref.target)
        if url.scheme in ('http', 'https'):
            external = True
            continue
        if url.scheme or url.netloc or ref.target.startswith('/'):
            raise StateError('Ссылка сохранённого ресурса недоступна для проверки')
        target = links.target(relative, url.path)
        candidate = root / target
        if not candidate.exists() and not candidate.is_symlink():
            source = _regular(source_root, target)
            if source.stat().st_size > 5_000_000:
                raise StateError('Источник ссылки слишком велик')
            content = source.read_bytes()
            if len(originals) >= 20000 or sum(len(value) for value in originals.values()) + len(content) > 64_000_000:
                raise StateError('История проекта слишком велика для набора')
            originals[target] = content
            candidate.parent.mkdir(parents=True, exist_ok=True)
            candidate.write_bytes(content)
        target_path = _regular(root, target)
        content = target_path.read_text(encoding='utf-8')
        if not links.address(target, content, list(links.parse(target, content)), unquote(url.fragment)):
            raise StateError(f'Ссылка сохранённого ресурса не разрешается: {ref.target}')
    return {**({"scenario_id": ids[0]} if ids and ids[0] else {}),
            'id':code, 'path':relative, 'link':relative + '#' + anchor, 'created':False,
            'complete':not external, 'issues':['Внешние ссылки записаны без сетевой проверки'] if external else []}


def _bind_scenario(path, output, scenario, label):
    """Update only the new QA row in the private bundle draft, before atomic publication."""
    matches = [(loc, row) for loc, row in trace._rows(path, []) if row.get("id") == output["id"]]
    if len(matches) != 1:
        raise StateError("Неоднозначная строка QA")
    location, row = matches[0]
    if row["scenario"] == label:
        return
    if row["scenario"] != scenario or not output["created"]:
        raise StateError("Проверьте ссылку QA на сценарий")
    raw = path.read_bytes().decode().splitlines(keepends=True)
    number = int(location.split(":")[-1]) - 1
    cells = re.split(r"(?<!\\)\|", raw[number])
    cells[list(row).index("scenario") + 1] = " " + label + " "
    raw[number] = "|".join(cells)
    path.write_bytes("".join(raw).encode())


def _matrix(path, entry, resources, outputs):
    if not isinstance(entry, dict) or set(entry) != {'requirement', 'tasks', 'qa'}:
        raise StateError('Строка матрицы требует requirement, tasks и qa')
    index = entry['requirement']
    tasks, qa = entry['tasks'], entry['qa']
    if type(index) is not int or not (0 <= index < len(outputs)) or resources[index]['kind'] != 'requirement':
        raise StateError('Нужно указать номер созданного требования')
    if not isinstance(tasks, list) or not tasks or not isinstance(qa, list) or not qa:
        raise StateError('Укажите задачи и проверки для матрицы')
    for indices, kind in ((tasks, 'task'), (qa, 'qa')):
        if any(type(n) is not int or n < 0 or n >= len(outputs) or resources[n]['kind'] != kind for n in indices):
            raise StateError('Неверная ссылка на запись набора')
    requirement = resources[index]
    scenario = requirement['scenario']['title']
    if any(resources[n]['case']['scenario'] != scenario for n in qa):
        raise StateError('Сценарий проверки должен совпадать со сценарием требования')
    from .domain import scenario_id
    stable = outputs[index].get("scenario_id")
    label = stable + " " + scenario if stable and not scenario_id(scenario) else scenario
    if stable:
        for n in qa:
            _bind_scenario(path.with_name("qa-plan.md"), outputs[n], scenario, label)
    spec_parts = Path(outputs[index]['path']).parts
    position = spec_parts.index('specs')
    capability = '/'.join(spec_parts[position+1:-1])
    values = {'capability': capability, 'requirement': outputs[index]['id'] + ' ' + requirement['title'],
              'scenario': label, 'test': '; '.join(outputs[n]['id'] for n in qa),
              'tasks': ', '.join(outputs[n]['id'] for n in tasks), 'implementation': '—', 'status': 'ожидает проверки'}
    # Do not impose one task's profile on other tasks sharing this scenario.
    shared = [resources[n].get("profiles", []) for n in tasks]
    values["profile"] = ", ".join(shared[0]) if all(p == shared[0] for p in shared) else ""
    if any('|' in x or '\n' in x for x in values.values()):
        raise StateError('Значения матрицы должны помещаться в ячейку')
    raw = path.read_bytes().decode('utf-8').splitlines(keepends=True)
    visible = {n - 1 for n, _ in trace._lines(path)}
    matches = []
    aliases = {'возможность': 'capability', 'требование': 'requirement', 'сценарий': 'scenario',
               'где реализовано': 'implementation', 'тест': 'test', 'статус': 'status', 'задачи': 'tasks', 'профиль': 'profile'}
    for i, line in enumerate(raw[:-1]):
        header = [aliases.get(x.strip().casefold(), x.strip().casefold()) for x in line.strip().strip('|').split('|')]
        if (i in visible and i+1 in visible and len(set(header)) == len(header) and set(header) <= values.keys()
            and {'requirement', 'scenario', 'test', 'tasks'} <= set(header)
            and re.fullmatch(r'\|[ :|\-]+\|\s*', raw[i+1])):
            end = i + 2
            while end < len(raw) and raw[end].lstrip().startswith('|'):
                end += 1
            matches.append((header, i + 2, end))
    if len(matches) != 1:
        raise StateError('Нужна одна поддерживаемая таблица матрицы')
    header, start, end = matches[0]
    newline = '\r\n' if any('\r\n' in line for line in raw) else '\n'
    row = '| ' + ' | '.join(values[column] for column in header) + ' |' + newline
    existing = []
    for line in raw[start:end]:
        cells = [cell.strip() for cell in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
        if len(cells) != len(header):
            raise StateError('Некорректная строка матрицы')
        current = dict(zip(header, cells))
        if current['requirement'] == values['requirement'] and current['scenario'] == values['scenario']:
            existing.append(current)
    if len(existing) > 1:
        raise StateError('Повтор строки матрицы для требования и сценария')
    if existing:
        if any(existing[0][field] != values[field] for field in ('test', 'tasks', 'capability') if field in existing[0]):
            raise StateError('Связи существующей строки матрицы расходятся с набором')
    else:
        if end and not raw[end-1].endswith(('\n', '\r')):
            raw[end-1] += newline
        raw.insert(end, row)
        path.write_bytes(''.join(raw).encode('utf-8'))


def create(project, change, resources, matrix):
    identifier(change)
    if not isinstance(resources, list) or not 1 <= len(resources) <= BUNDLE_LIMIT or not all(isinstance(r, dict) for r in resources):
        raise StateError(f'Нужен список от 1 до {BUNDLE_LIMIT} ресурсов')
    if not isinstance(matrix, list) or len(matrix) > BUNDLE_LIMIT:
        raise StateError('Проверьте строки матрицы')
    root = project.planning
    with writing(root) as folder:
        paths = history(root, change, resources)
        originals = {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}
        with tempfile.TemporaryDirectory(prefix='spydell-bundle-') as name:
            draft = Path(name).resolve()
            for path, data in originals.items():
                target = draft / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            staged = Project(draft)
            outputs = []
            for item in resources:
                resource = copy.deepcopy(item)
                original = copy.deepcopy(item)
                if 'references' in resource:
                    for ref, initial in zip(resource['references'], original['references']):
                        if isinstance(ref, dict) and 'target' in ref:
                            value = ref['target']
                            if isinstance(value, str) and re.fullmatch(r'@[0-9]+', value):
                                index = int(value[1:])
                                if index >= len(outputs):
                                    raise StateError('Ссылка на будущую или отсутствующую запись набора')
                                initial['target'] = resources[index]['path'] + '#' + outputs[index]['link'].split('#', 1)[1]
                            ref['target'] = _reference(ref['target'], outputs, 'link')
                if 'dependencies' in resource:
                    resource['dependencies'] = [_reference(d, outputs, 'id') for d in resource['dependencies']]
                    original['dependencies'] = [_reference(d, outputs, 'id') for d in original['dependencies']]
                outputs.append(_existing(draft, change, original, root, originals) or write(staged, change, resource, identity_resource=original))
            # A staged project's generated maps are private to the draft.
            for output in outputs:
                output.pop('initialization', None)
            matrix_path = f'openspec/changes/{change}/acceptance/spec-matrix.md'
            if matrix:
                _regular(draft, matrix_path)
                for entry in matrix:
                    _matrix(draft / matrix_path, entry, resources, outputs)
            changes = []
            for name, old in originals.items():
                target = draft / name
                if target.is_file() and target.read_bytes() != old:
                    changes.append((name, old, target.read_bytes().decode('utf-8')))
            # Detect history additions, removals and changed source files before allocating IDs.
            current = _markdown_files(root, root / 'openspec') + _markdown_files(root, root / 'docs')
            if {p.relative_to(root).as_posix() for p in current} != {p for p in originals if p.endswith('.md') and p.startswith(('openspec/', 'docs/'))}:
                raise StateError('История изменилась во время подготовки набора')
            if any(_regular(root, name).read_bytes() != old for name, old in originals.items()):
                raise StateError('Источник изменился во время подготовки набора')
            initialization = None
            if changes:
                from .initialize import initialize_missing_locked
                initialization = initialize_missing_locked(project, folder)
            applied = commit(root, changes)
        return {'resources': outputs, 'matrix_rows': len(matrix), **applied,
                **({'initialization': initialization} if initialization else {})}
