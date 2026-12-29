"""Edit one existing OpenSpec item without changing its identity or other links."""

from contextlib import contextmanager
import hashlib
import re
from urllib.parse import urlsplit

from . import graph, links, task_metadata, trace
from .question_resources import _reference
from .storage import _regular
from .resource_writer import QA, TASK, guard_qa_table
from .transaction import commit, writing
from .state import StateError, identifier

_REQUIREMENT = re.compile(r'^###\s+Requirement:\s*(.+?)\s*$', re.I)
_CODE = re.compile(r'[A-Za-z]+\d+')


class RevisionError(StateError):
    """Distinguish revision errors without changing the single-record message."""


@contextmanager
def _field(name):
    try:
        yield
    except (ValueError, OSError) as exc:
        raise StateError(f'{name}: {exc}') from exc


def _locate(path, kind, code, document=None):
    if document is None:
        document = path.read_bytes().decode('utf-8')
    visible = list(trace._visible_lines(document, preserve_indent=True))
    found = []
    for number, line in visible:
        match = (TASK.match(line) if kind == 'task' else
                 _REQUIREMENT.match(line) if kind == 'requirement' else QA.match(line))
        if match:
            value = match[1].rstrip('#').strip() if kind == 'requirement' else match[1]
            if kind == 'requirement' and _CODE.fullmatch(code):
                value = value.split(maxsplit=1)[0] if value else ''
            if (value.casefold() == code.casefold() if _CODE.fullmatch(code) or kind != 'requirement'
                    else value == code):
                found.append(number - 1)
    if len(found) != 1:
        raise StateError('Запись не найдена или её идентификатор неоднозначен')
    start = found[0]
    lines = document.splitlines(keepends=True)
    if kind == 'requirement':
        end = next((number - 1 for number, line in visible if number > start + 1
                    and re.match(r'^#{1,3}\s+', line)), len(lines))
        if end > start and re.fullmatch(r'\s*<!-- spydell:resource:[0-9a-f]{64}:[A-Za-z0-9.-]+ -->\s*', lines[end-1]):
            end -= 1
    else:
        end = start + 1
    return start, end, lines


def _revision(record):
    return hashlib.sha256(record.encode('utf-8')).hexdigest()


def _canonical(path, target):
    parsed = urlsplit(target)
    return target if parsed.scheme in {'http', 'https'} else links.target(path, target)


def _additions(root, path, path_name, current, references):
    if not isinstance(references, list) or len(references) > 30:
        raise StateError('Проверьте список ссылок')
    existing = {(_canonical(path_name, r.target), r.relation) for r in links.occurrences(current)}
    addition, issues = [], []
    for ref in references:
        rendered, verified = _reference(root, path, ref)
        target = (_canonical(path_name, next(links.occurrences(rendered)).target), ref['type'])
        if not verified:
            issues = ['Внешние ссылки записаны без сетевой проверки']
        if target not in existing:
            existing.add(target)
            addition.append(rendered)
    return addition, issues


def _validate_path(project, change, resource):
    identifier(change)
    if not isinstance(resource, dict):
        raise StateError('Нужен объект resource')
    allowed = {'kind', 'path', 'id', 'mode', 'revision', 'replacements', 'references', 'dependencies'}
    if set(resource) - allowed or not {'kind', 'path', 'id', 'mode'} <= resource.keys():
        raise StateError('Проверьте поля resource')
    kind, path_name, code, mode = (resource[k] for k in ('kind', 'path', 'id', 'mode'))
    patterns = {'task': r'\d+(?:\.\d+)*', 'requirement': r'[^\r\n]{1,200}', 'qa': r'Q(?:A-)?\d+'}
    if not isinstance(kind, str) or kind not in patterns or not isinstance(code, str) or not re.fullmatch(patterns[kind], code, re.I) or not code.strip() or code != code.strip():
        raise StateError('Проверьте вид и идентификатор ресурса')
    if not isinstance(mode, str) or mode not in {'read', 'update'}:
        raise StateError('Режим должен быть read или update')
    if not isinstance(path_name, str):
        raise StateError('Укажите path')
    root = project.planning
    base = root / 'openspec' / 'changes' / change
    if not base.is_dir() or base.resolve() != base:
        raise StateError('Пакет недоступен или неоднозначен')
    path = _regular(root, path_name)
    if not path.is_relative_to(base):
        raise StateError('Документ должен находиться в выбранном пакете')
    name = path.relative_to(base).as_posix()
    from .task_files import files as task_files
    if (kind == 'task' and path not in task_files(root, change) or kind == 'qa' and name != 'acceptance/qa-plan.md'
        or kind == 'requirement' and (not name.startswith('specs/') or not name.endswith('/spec.md'))):
        raise StateError('Документ не соответствует виду ресурса')
    if mode == 'read' and set(resource) != {'kind', 'path', 'id', 'mode'}:
        raise StateError('Чтение принимает только вид, путь, идентификатор и режим')
    if mode == 'update' and not re.fullmatch(r'[0-9a-f]{64}', resource.get('revision', '') if isinstance(resource.get('revision'), str) else ''):
        raise RevisionError('Для изменения нужна редакция из read')
    return root, path, path_name, kind, code, mode


def _replace(record, kind, changes):
    if not isinstance(changes, list) or len(changes) > 30:
        raise StateError('Проверьте замены')
    from .domain import scenario_id

    def structure(text):
        parts = []
        for line in text.splitlines():
            if re.match(r'^\s*#{1,6}\s+', line):
                label = line.removeprefix("#### Scenario:").strip()
                stable = scenario_id(label) if line.startswith("#### Scenario:") else None
                parts.append(('heading', stable or line))
            elif marker := re.match(r'^\s*[-*]\s+\*\*(?:WHEN|THEN|GIVEN|AND)\*\*', line, re.I):
                parts.append(('scenario', marker[0]))
        return parts

    before_structure = structure(record) if kind == 'requirement' else None
    for change in changes:
        if not isinstance(change, dict) or set(change) != {'old', 'new'}:
            raise StateError('Замена требует old и new')
        old, new = change['old'], change['new']
        if not isinstance(old, str) or not old or not isinstance(new, str) or len(new) > 12000:
            raise StateError('Проверьте текст замены')
        if any(c in value for value in (old, new) for c in '\n\r<>[]|`'):
            raise StateError('Замены выполняются внутри текста одной строки; ссылки передаются отдельно')
        pos = record.find(old)
        if pos < 0 or record.find(old, pos + 1) >= 0:
            raise StateError('Исходный фрагмент не найден или неоднозначен')
        if kind == 'requirement':
            line_start = record.rfind('\n', 0, pos) + 1
            line_end = record.find('\n', pos)
            line = record[line_start:line_end if line_end >= 0 else len(record)]
            if re.match(r'^\s*#{1,6}\s+', line):
                if not (line.startswith("#### Scenario:") and scenario_id(line.partition(":")[2].strip())):
                    raise StateError('Заголовки требования и сценариев сохраняются: ссылки на них должны работать')
            marker = re.match(r'^\s*[-*]\s+\*\*(?:WHEN|THEN|GIVEN|AND)\*\*', line, re.I)
            if marker and pos < line_start + marker.end():
                raise StateError('Служебное обозначение сценария сохраняется')
        if kind == 'task':
            task = TASK.match(record)
            if not task or pos < task.end():
                raise StateError('Номер и отметка задачи сохраняются')
            description, errors = task_metadata.graph_description(record)
            if errors:
                raise StateError('; '.join(errors))
            if any(pos < end and pos + len(old) > start
                   for start, end, _ in task_metadata.dependencies(description)):
                raise StateError('Для зависимостей используйте dependencies')
        if kind == 'qa' and pos < record.find('|', 1) + 1:
            raise StateError('Идентификатор проверки сохраняется')
        for match in links.LINK.finditer(record):
            if pos < match.end() and pos + len(old) > match.start():
                raise StateError('Существующую ссылку нельзя заменить как обычный текст')
        for match in re.finditer(r'<!--.*?-->|<a\b[^>]*></a>', record, re.S):
            if pos < match.end() and pos + len(old) > match.start():
                raise StateError('Служебные метки и адреса сохраняются')
        record = record[:pos] + new + record[pos + len(old):]
        if kind == 'task' and (not (updated_task := TASK.match(record)) or updated_task[1] != task[1]):
            raise StateError('Номер и отметка задачи сохраняются')
    if kind == 'requirement' and structure(record) != before_structure:
        raise StateError('Структура требования и сценариев должна сохраняться')
    return record


def _tasks(path, document=None):
    from .state import _BOX, task_paragraph
    if document is None:
        document = path.read_text(encoding='utf-8')
    lines = document.splitlines()
    tasks = []
    for number, line in trace._visible_lines(document, preserve_indent=True):
        if _BOX.match(line):
            checked, description, _ = task_paragraph(lines, number)
            tasks.append({'description': description, 'done': checked,
                          'sourcePath': str(path), 'line': number})
    return tasks


def validate_dependencies(root, change, proposed):
    """Check all edited task files together, including changes in the same file."""
    from .task_files import files as task_files
    tracked = task_files(root, change)
    base = root / 'openspec' / 'changes' / change
    for snapshot, error in (({}, 'Сначала исправьте существующий граф задач'),
                            (proposed, 'Изменение нарушает граф задач или отметки')):
        tasks = [item for source in tracked for item in _tasks(source, snapshot.get(source))]
        if issues := graph.analyze(tasks, directory=base)['issues']:
            raise StateError(f'dependencies: {error}. {issues[0]}')


def prepare(root, resource, path, document):
    """Plan a single edit against a snapshot. The caller owns validation of the path and the lock."""
    path_name, kind, code, mode = (resource[k] for k in ('path', 'kind', 'id', 'mode'))
    if kind == 'qa' and mode == 'update':
        guard_qa_table(path, code)
    start, end, lines = _locate(path, kind, code, document)
    match = (TASK.match(lines[start]) if kind == 'task' else
             _REQUIREMENT.match(lines[start]) if kind == 'requirement' else QA.match(lines[start]))
    heading = match[1].rstrip('#').strip() if kind == 'requirement' else match[1]
    code = heading.split(maxsplit=1)[0] if kind == 'requirement' and _CODE.fullmatch(code) else heading
    record = ''.join(lines[start:end])
    current_revision = _revision(record)
    anchor = (links.slug('Requirement: ' + heading) if kind == 'requirement' and not _CODE.fullmatch(code)
              else f'{kind}-{code.lower().replace(".", "-")}')
    natural_anchor = kind == 'requirement' and links.slug('Requirement: ' + heading) == anchor
    anchors = links.explicit_anchor_lines(document, anchor)
    if len(anchors) > 1 or (anchors and not start + 1 <= anchors[0] <= end
                             and not (kind == 'requirement' and anchors[0] == start)):
        raise StateError('Постоянный адрес занят другой записью')
    if anchors and not links.address(path_name, document, list(links.parse(path_name, document)), anchor):
        raise StateError('Постоянный адрес неоднозначен')
    if natural_anchor and not links.address(path_name, document, list(links.parse(path_name, document)), anchor):
        raise StateError('Заголовок требования неоднозначен')
    current_link = f'{path_name}#{anchor}' if anchors or natural_anchor else None
    if mode == 'read':
        return start, end, record, {'id': code, 'path': path_name, 'link': current_link, 'revision': current_revision,
                'content': record, 'complete': True}
    if resource['revision'] != current_revision:
        raise RevisionError('Запись изменилась после чтения; прочитайте её снова')
    if kind != 'task' and 'dependencies' in resource:
        raise StateError('dependencies: Зависимости доступны только для задач')
    changes = resource.get('replacements', [])
    refs = resource.get('references', [])
    if not changes and not refs and 'dependencies' not in resource:
        raise StateError('Нет изменений')
    with _field('replacements'):
        updated = _replace(record, kind, changes)
        if kind == 'task':
            from .assignments import task_settings
            task_settings(updated)
            if changes:
                before = task_metadata.dependencies(task_metadata.graph_description(record)[0])
                after = task_metadata.dependencies(task_metadata.graph_description(updated)[0])
                if [d[2] for d in before] != [d[2] for d in after]:
                    raise StateError('Для зависимостей используйте dependencies')
    if 'dependencies' in resource:
        with _field('dependencies'):
            dependencies = resource['dependencies']
            if not isinstance(dependencies, list) or any(not isinstance(d, str) or not re.fullmatch(r'\d+(?:\.\d+)*', d) for d in dependencies) or len(set(dependencies)) != len(dependencies):
                raise StateError('Проверьте зависимости')
            description, metadata_errors = task_metadata.graph_description(updated)
            if metadata_errors:
                raise StateError('; '.join(metadata_errors))
            fields = task_metadata.dependencies(description)
            if len(fields) != 1 or fields[0][2] is None:
                raise StateError('Нужно однозначное поле зависимостей')
            left, right, _ = fields[0]
            suffix = updated[right:]
            if not suffix.startswith('.'):
                suffix = '.' + suffix
            updated = updated[:left] + task_metadata.dependency_text(dependencies) + suffix
    with _field('references'):
        addition, issues = _additions(root, path, path_name, updated, refs)
        if kind == 'qa' and any('|' in ref for ref in addition):
            raise StateError('Символ | недопустим в ссылках таблицы QA')
    newline = '\r\n' if '\r\n' in document else '\n'
    if not anchors and not natural_anchor:
        if any(p.heading and links.slug(p.heading) == anchor for p in links.parse(path_name, document)):
            raise StateError('Постоянный адрес занят заголовком')
        if kind == 'task':
            match = TASK.match(updated)
            updated = updated[:match.end()] + f' <a id="{anchor}"></a>' + updated[match.end():]
        elif kind == 'requirement':
            first_end = updated.find('\n')
            if first_end < 0:
                raise StateError('Заголовок требования должен оканчиваться переводом строки')
            updated = updated[:first_end + 1] + f'<a id="{anchor}"></a>{newline}' + updated[first_end + 1:]
        else:
            position = updated.rfind('|')
            if position < 0:
                raise StateError('Некорректная таблица проверок')
            updated = updated[:position].rstrip() + f' <a id="{anchor}"></a> ' + updated[position:]
    if addition:
        if kind == 'task':
            updated = updated.rstrip('\r\n') + ' ' + ' '.join(addition) + newline
        elif kind == 'requirement':
            lines_in_record = updated.splitlines(keepends=True)
            where = next((i for i, line in enumerate(lines_in_record) if re.match(r'^####\s+Scenario:', line)), len(lines_in_record))
            lines_in_record.insert(where, newline + newline.join(f'- {ref}' for ref in addition) + newline + newline)
            updated = ''.join(lines_in_record)
        else:
            cells = re.split(r'(?<!\\)\|', updated.rstrip('\r\n'))
            if len(cells) != 10 or cells[1].strip().casefold() != code.casefold():
                raise StateError('Нужна таблица QA с восемью столбцами')
            cells[6] = cells[6].rstrip() + ' ' + ' '.join(addition) + ' '
            updated = '|'.join(cells) + newline
    lines[start:end] = [updated]
    result = ''.join(lines)
    parts = list(links.parse(path_name, result))
    if not links.address(path_name, result, parts, anchor):
        raise StateError('Постоянный адрес не разрешается однозначно')
    return start, end, updated, {
        'id': code, 'path': path_name, 'link': f'{path_name}#{anchor}', 'revision': _revision(updated),
        'changed': result != document, 'complete': not issues, 'issues': issues,
    }


def edit(project, change, resource):
    """Read an item or apply a revision-checked change under the project lock."""
    root, path, path_name, kind, code, mode = _validate_path(project, change, resource)
    with writing(root) as folder:
        path = _regular(root, path_name)
        original = path.read_bytes()
        document = original.decode('utf-8')
        start, end, updated, output = prepare(root, resource, path, document)
        if output.get('changed') or 'dependencies' in resource:
            lines = document.splitlines(keepends=True)
            lines[start:end] = [updated]
            result = ''.join(lines)
            if 'dependencies' in resource:
                validate_dependencies(root, change, {path: result})
        if output.get('changed'):
            from .initialize import initialize_missing_locked
            initialization = initialize_missing_locked(project, folder)
            commit(root, [(path_name, original, result)])
            if initialization:
                output['initialization'] = initialization
        return output
