"""Write stable, source-local OpenSpec resources under a shared project lock."""

import hashlib
import json
import re
from pathlib import Path

from . import links, trace
from .question_resources import _reference
from .storage import _markdown_files, _regular
from .transaction import commit, writing
from .state import StateError, identifier

from .domain import MARK, TASK, REQ, QA, scenario_id


def _text(value, label, *, one_line=True):
    if not isinstance(value, str) or not value.strip() or len(value) > 12000:
        raise StateError(f'Проверьте {label}')
    if one_line and ('\n' in value or '\r' in value):
        raise StateError(f'{label}: нужна одна строка')
    if '<!--' in value or '<a ' in value or any(links.occurrences(value)):
        raise StateError(f'{label}: передайте ссылки отдельно')
    return value.strip()


def _section(path, document, name):
    visible = list(trace._lines(path))
    headers = [(n, len(m[1])) for n, line in visible
               if (m := re.match(r'^(#{1,6})\s+(.+?)\s*$', line)) and m[2] == name]
    if len(headers) != 1:
        raise StateError('Раздел не найден или неоднозначен')
    start, level = headers[0]
    end = next((n - 1 for n, line in visible if n > start
                and (m := re.match(r'^(#{1,6})\s+', line)) and len(m[1]) <= level),
               len(document.splitlines()))
    return start, end


def guard_qa_table(path, code=None):
    target = path.with_name("testing.yaml")
    if target.exists() or target.is_symlink():
        from .testing.inputs import read_yaml
        plan = read_yaml(_regular(path.parent, target.name), "spydell.plan/v2")
        address = "acceptance/testing.yaml#checks"
        if code:
            address += "." + code.upper()
            checks = plan.get("checks")
            if isinstance(checks, dict) and isinstance(item := checks.get(code.upper()), dict):
                if case := item.get("case"):
                    address += f' и {Path(plan["catalog"]).parent}/cases/{case}.yaml'
        raise StateError(f"Таблицу Cases обновляет sync. Исправьте {address}")


def next_qa_number(history):
    ids = []
    for source in history:
        for _, line in trace._lines(source):
            ids.extend(int(n) for n in re.findall(r'\bQ(?:A-)?(\d+)\b', line, re.I))
    return max(ids, default=0) + 1


def write(project, change, resource, *, identity_resource=None):
    """Append one item. The request content is its idempotency key."""
    identifier(change)
    if not isinstance(resource, dict):
        raise StateError('Нужен объект resource')
    kind = resource.get('kind')
    allowed = {'kind', 'path', 'section', 'references', 'title', 'text', 'dependencies', 'scenario', 'case', 'profiles', 'required_skills'}
    if not isinstance(kind, str) or kind not in {'task', 'requirement', 'qa'} or set(resource) - allowed:
        raise StateError('Неизвестный вид или поле ресурса')
    common = {'kind', 'path', 'section', 'references'}
    permitted = {'task': common | {'text', 'dependencies', 'profiles', 'required_skills'},
                 'requirement': common | {'title', 'text', 'scenario'},
                 'qa': common | {'case'}}[kind]
    if set(resource) - permitted:
        raise StateError('Поля не соответствуют виду ресурса')
    path_name = resource.get('path')
    if not isinstance(path_name, str):
        raise StateError('Укажите path')
    root = project.planning
    base = root / 'openspec' / 'changes' / change
    if not base.is_dir() or base.resolve() != base:
        raise StateError('Пакет недоступен или неоднозначен')
    path = _regular(root, path_name)
    if not path.is_relative_to(base):
        raise StateError('Документ должен находиться в выбранном пакете')
    path_name = path.relative_to(root).as_posix()
    resource = {**resource, 'path': path_name}
    relative = path.relative_to(base).as_posix()
    from .task_files import files as task_files
    if (kind == 'task' and path not in task_files(root, change) or
        kind == 'qa' and relative != 'acceptance/qa-plan.md' or
        kind == 'requirement' and (not relative.startswith('specs/') or not relative.endswith('/spec.md'))):
        raise StateError('Документ не соответствует виду ресурса')
    section = _text(resource.get('section'), 'раздел')
    refs = resource.get('references', [])
    if not isinstance(refs, list) or len(refs) > 30:
        raise StateError('Проверьте ссылки')
    with writing(root) as folder:
        path = _regular(root, path_name)
        if kind == 'qa':
            guard_qa_table(path)
        original = path.read_bytes()
        document = original.decode('utf-8')
        rendered = [_reference(root, path, r) for r in refs]
        issues = ['Внешние ссылки записаны без сетевой проверки'] if any(not ok for _, ok in rendered) else []
        key = hashlib.sha256(json.dumps([change, identity_resource or resource], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        history = _markdown_files(root, base)
        existing = [(item, m[2]) for item in history for m in MARK.finditer(item.read_text(encoding='utf-8')) if m[1] == key]
        if len(existing) > 1:
            raise StateError('Повтор служебной метки')
        if existing:
            found, code = existing[0]
            current_name = found.relative_to(root).as_posix()
            current_document = found.read_text(encoding='utf-8')
            anchor = f'{kind}-{code.lower().replace(".", "-")}'
            if not links.address(current_name, current_document, list(links.parse(current_name, current_document)), anchor):
                raise StateError('Записанный ресурс потерял свой однозначный адрес')
            return {'id': code, 'path': current_name, 'link': f'{current_name}#{anchor}',
                    'created': False, 'complete': not issues, 'issues': issues}
        start, end = _section(path, document, section)
        raw = document.splitlines(keepends=True)
        newline = '\r\n' if '\r\n' in document else '\n'
        reftext = ' '.join(s for s, _ in rendered)
        # Scan the entire package, including old mentions, to avoid reusing referenced IDs.
        for item in history:
            _regular(root, item.relative_to(root).as_posix())
        if kind == 'task':
            text = _text(resource.get('text'), 'текст задачи')
            from .task_metadata import controls, dependency_hint, dependency_text, graph_description, has_assessment
            description, metadata_errors = graph_description(text)
            if metadata_errors:
                raise StateError('; '.join(metadata_errors))
            if hint := dependency_hint(description):
                raise StateError(hint)
            if re.search(r'\bblocked-by:[^;)\n]*$', text, re.I):
                text += ';'
            elif has_assessment(text) and text[-1] not in '.;!?':
                text += '.'
            from .assignments import task_fields, task_settings
            from .focus import AREA_LABEL
            text = controls(text) + task_fields(resource)
            if len(AREA_LABEL.findall(text)) > 1:
                raise StateError('Укажите одно поле Areas')
            task_settings(text)
            dependencies = resource.get('dependencies', [])
            if not isinstance(dependencies, list) or any(not isinstance(d, str) or not re.fullmatch(r'\d+(?:\.\d+)*', d) for d in dependencies) or len(set(dependencies)) != len(dependencies):
                raise StateError('Проверьте зависимости')
            from .state import _BOX
            if any(_BOX.match(line) and not TASK.match(line) for task_path in task_files(root, change)
                   for _, line in trace._lines(task_path)):
                raise StateError('Сначала укажите номера всех задач пакета')
            tasks = [m[1] for task_path in task_files(root, change)
                     for _, line in trace._lines(task_path) if (m := TASK.match(line))]
            if len(set(tasks)) != len(tasks) or any(d not in tasks for d in dependencies):
                raise StateError('Повтор номера задачи или отсутствует предшественник')
            in_section = [m[1] for n, line in trace._lines(path) if start < n <= end and (m := TASK.match(line))]
            groups = {t.rsplit('.', 1)[0] for t in in_section}
            if not groups and (m := re.match(r'^(\d+)\.', section)):
                groups = {m[1]}
            if len(groups) != 1:
                raise StateError('Нельзя однозначно определить группу задач')
            group = groups.pop()
            mentioned = []
            for source in history:
                for _, line in trace._lines(source):
                    mentioned += [m[1] for m in re.finditer(r'(?<![\d.])(' + re.escape(group) + r'\.\d+)(?![\d.])', line)]
            number = max((int(t.rsplit('.', 1)[1]) for t in mentioned), default=0) + 1
            code = f'{group}.{number}'
            dep = dependency_text(dependencies)
            anchor = f'task-{code.replace(".", "-")}'
            block = f'<!-- spydell:resource:{key}:{code} -->{newline}- [ ] {code} <a id="{anchor}"></a>{text} {dep}. {reftext}'.rstrip() + newline
        elif kind == 'requirement':
            title = _text(resource.get('title'), 'название требования')
            text = _text(resource.get('text'), 'текст требования')
            scenario = resource.get('scenario')
            if not isinstance(scenario, dict) or set(scenario) != {'title', 'when', 'then'}:
                raise StateError('Нужны title, when и then сценария')
            stitle, when, then = (_text(scenario[k], k) for k in ('title', 'when', 'then'))
            stable = scenario_id(stitle) or "SC-" + key[:16]
            if any(scenario_id(line.removeprefix("#### Scenario:").strip()) == stable
                   for source in history for _, line in trace._lines(source)
                   if line.startswith("#### Scenario:")):
                raise StateError("Повтор ID сценария")
            if not scenario_id(stitle):
                stitle = stable + " " + stitle
            prefixes = {m[1].upper() for _, line in trace._lines(path) if (m := REQ.match(line))}
            if len(prefixes) > 1:
                raise StateError('В спецификации несколько префиксов требований')
            prefix = next(iter(prefixes), 'REQ')
            numbers = []
            requirement_history = _markdown_files(root, root / 'openspec')
            for source in requirement_history:
                _regular(root, source.relative_to(root).as_posix())
                for _, line in trace._lines(source):
                    numbers.extend(int(m[1]) for m in re.finditer(r'(?<![A-Za-z0-9])' + re.escape(prefix) + r'(\d+)\b', line, re.I))
            code = f'{prefix}{max(numbers, default=0) + 1}'
            anchor = f'requirement-{code.lower()}'
            block = (f'{newline}<!-- spydell:resource:{key}:{code} -->{newline}'
                     f'### Requirement: {code} {title}{newline}<a id="{anchor}"></a>{newline}{newline}{text} {reftext}{newline}{newline}'
                     f'#### Scenario: {stitle}{newline}{newline}- **WHEN** {when}{newline}- **THEN** {then}{newline}{newline}')
        else:
            case = resource.get('case')
            fields = ('role', 'preconditions', 'actions', 'expected', 'observed', 'scenario', 'executor')
            if not isinstance(case, dict) or set(case) != set(fields):
                raise StateError('Для QA нужны role, preconditions, actions, expected, observed, scenario, executor')
            values = [_text(case[f], f) for f in fields]
            if any('|' in x for x in values):
                raise StateError('Символ | недопустим в ячейках QA')
            if '|' in reftext:
                raise StateError('Символ | недопустим в ссылках таблицы QA')
            number = next_qa_number(history)
            code = f'Q{number:02d}'
            anchor = f'qa-{code.lower()}'
            values[4] += (' ' + reftext) if reftext else ''
            values[-1] += f' <a id="{anchor}"></a><!-- spydell:resource:{key}:{code} -->'
            block = '| ' + ' | '.join([code, *values]) + ' |' + newline
            from .readiness import QA_HEADER, normalize_qa_header
            tables = []
            for i in range(start, end - 1):
                columns = normalize_qa_header(raw[i].strip().strip('|').split('|'))
                if columns == QA_HEADER and re.fullmatch(r'\|[ :|\-]+\|\s*', raw[i + 1]):
                    last = i + 2
                    while last < end and raw[last].lstrip().startswith('|'):
                        if not QA.match(raw[last]):
                            raise StateError('Некорректная строка таблицы проверок')
                        last += 1
                    tables.append(last)
            if len(tables) != 1:
                raise StateError('Нужна одна таблица проверок с ожидаемыми столбцами')
            end = tables[0]
        if end and not raw[end - 1].endswith(('\n', '\r')):
            raw[end - 1] += newline
        raw.insert(end, block)
        updated = ''.join(raw)
        if any(p.heading and links.slug(p.heading) == anchor for p in links.parse(path_name, document)):
            raise StateError('Адрес уже занят заголовком')
        if not links.address(path_name, updated, list(links.parse(path_name, updated)), anchor):
            raise StateError('Созданный адрес не разрешается однозначно')
        from .initialize import initialize_missing_locked
        initialization = initialize_missing_locked(project, folder)
        commit(root, [(path_name, original, updated)])
        return {'id': code, 'path': path_name, 'link': f'{path_name}#{anchor}', 'created': True,
                'complete': not issues, 'issues': issues,
                **({'scenario_id': stable} if kind == 'requirement' else {}),
                **({'initialization': initialization} if initialization else {})}
