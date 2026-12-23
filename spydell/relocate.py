"""Preview and move one requirement or task, preserving direct Markdown links."""

import fcntl
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from . import links, trace
from .question_resources import _markdown_files, _regular
from .resource_editor import _locate
from .resource_writer import QA, _lock_folder, _section
from .state import StateError, identifier
from .transaction import commit, pending


def _sources(root):
    paths = _markdown_files(root, root / 'openspec') + _markdown_files(root, root / 'docs')
    readme = root / 'README.md'
    if readme.exists() or readme.is_symlink():
        paths.append(_regular(root, 'README.md'))
    if len(paths) > 20000 or sum(p.stat().st_size for p in paths) > 64_000_000:
        raise StateError('Слишком много документов для проверки ссылок')
    return sorted(set(paths))


def _dest(origin, dest, fragment):
    relative = os.path.relpath(dest, str(Path(origin).parent)).replace(os.sep, '/')
    if origin == dest:
        relative = ''
    return quote(relative, safe='/._~-') + ('#' + fragment if fragment else '')


def _rewrite(text, origin, source, destination, anchors, *, moved=False):
    lines = text.splitlines(keepends=True)
    refs, edits = [], []
    def replacement_for(target_url):
        url = urlsplit(target_url)
        if url.scheme or url.netloc or target_url.startswith('/'):
            return None
        name, frag = url.path, url.fragment
        resolved = links.target(source if moved else origin, name)
        target = destination if resolved == source and unquote(frag) in anchors else resolved
        should_rewrite = (resolved == source and unquote(frag) in anchors) or moved
        if not should_rewrite:
            return None
        replacement = _dest(origin, target, '')
        if '?' in target_url.split('#', 1)[0]:
            replacement += '?' + url.query
        if '#' in target_url:
            replacement += '#' + frag
        return replacement if replacement != target_url else None
    for ref in links.occurrences(text):
        replacement = replacement_for(ref.target)
        if replacement is None:
            continue
        row, start = ref.line - 1, ref.column - 1
        if lines[row][start:start+len(ref.target)] != ref.target:
            raise StateError('Не удалось однозначно определить положение ссылки')
        edits.append((row, start, ref.target, replacement))
        refs.append({'path':origin, 'line':ref.line, 'column':ref.column,
                     'old':ref.target, 'new':replacement, 'relation':ref.relation})
    fence = None
    comment = False
    for row, line in enumerate(lines):
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = None
            continue
        if comment or stripped.startswith('<!--'):
            comment = '-->' not in stripped
            continue
        if marker := re.match(r'^\s*(`{3,}|~{3,})', line):
            fence = marker[1]
            continue
        match = re.match(r'^(?: {0,3}(?:>[ \t]*|[-*+][ \t]+|\d{1,9}[.)][ \t]+))* {0,3}\[[^\]\n]+\]:[ \t]*(?:<([^>\n]+)>|(\S+))', line)
        if not match:
            continue
        group = 1 if match[1] else 2
        old = match[group]
        replacement = replacement_for(old)
        if replacement is None:
            continue
        start = match.start(group)
        edits.append((row, start, old, replacement))
        refs.append({'path':origin, 'line':row + 1, 'column':start + 1,
                     'old':old, 'new':replacement, 'relation':'reference_definition'})
    for row, start, old, new in sorted(edits, reverse=True):
        lines[row] = lines[row][:start] + new + lines[row][start+len(old):]
    return ''.join(lines), refs


def _move_matrix(text, code, base, source, destination):
    """Keep capability-qualified matrix rows attached to a moved requirement."""
    src = source.relative_to(base / 'specs').parent.as_posix()
    dst = destination.relative_to(base / 'specs').parent.as_posix()
    if src == dst:
        return text
    lines = text.splitlines(keepends=True)
    with tempfile.TemporaryDirectory(prefix='spydell-matrix-') as name:
        path = Path(name) / 'spec-matrix.md'
        path.write_bytes(text.encode('utf-8'))
        issues = []
        rows = list(trace._rows(path, issues))
    if issues:
        raise StateError('Матрица неоднозначна; сначала исправьте таблицу')
    for location, row in rows:
        title = row.get('requirement', row.get('требование', ''))
        if not re.match(r'^' + re.escape(code) + r'(?=\s|$)', title, re.I):
            continue
        field = next((k for k in ('capability', 'возможность', 'путь возможности', 'путь') if k in row), None)
        if not field:
            continue
        value = row[field]
        variants = {src:dst, src + '/spec.md':dst + '/spec.md', 'specs/' + src:'specs/' + dst,
                    'specs/' + src + '/spec.md':'specs/' + dst + '/spec.md'}
        if value not in variants:
            raise StateError(f'Неоднозначная возможность в матрице для {code}')
        line = int(location.rsplit(':', 1)[1]) - 1
        cells = re.split(r'(?<!\\)\|', lines[line])
        matches = [i for i, cell in enumerate(cells) if cell.strip() == value]
        if len(matches) != 1:
            raise StateError(f'Ячейка возможности в матрице для {code} неоднозначна')
        i = matches[0]
        cells[i] = cells[i].replace(value, variants[value], 1)
        lines[line] = '|'.join(cells)
    return ''.join(lines)


def _reference_labels(text):
    definitions, uses, explicit = set(), set(), set()
    fence = None
    comment = False
    normalize = lambda value: ' '.join(value.split()).casefold()
    for line in text.splitlines():
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = None
            continue
        if comment or stripped.startswith('<!--'):
            comment = '-->' not in stripped
            continue
        if marker := re.match(r'^\s*(`{3,}|~{3,})', line):
            fence = marker[1]
            continue
        content = re.sub(r'^\s*(?:(?:>\s*)|(?:[-*+]\s+)|(?:\d+[.)]\s+))*', '', line)
        if definition := re.match(r'^\[([^\]\n]+)\]:', content):
            definitions.add(normalize(definition[1]))
            continue
        for match in re.finditer(r'\[([^\]\n]+)\]\[([^\]\n]*)\]', content):
            value = normalize(match[2] or match[1])
            uses.add(value)
            explicit.add(value)
        for match in re.finditer(r'\[([^\]\n]+)\](?!\(|\[|:)', content):
            uses.add(normalize(match[1]))
    return definitions, uses, explicit


def _prepare(root, request):
    if not isinstance(request, dict) or set(request) != {'change', 'kind', 'id', 'source', 'destination', 'section'}:
        raise StateError('Укажите change, kind, id, source, destination и section')
    change = identifier(request['change'])
    kind = request['kind']
    if kind not in {'task', 'requirement', 'qa'}:
        raise StateError('Перемещение поддерживает задачу, требование или проверку')
    if not all(isinstance(request[k], str) and request[k].strip() and '\n' not in request[k] for k in ('id', 'source', 'destination', 'section')):
        raise StateError('Проверьте параметры перемещения')
    base = root / 'openspec/changes' / change
    source = _regular(root, request['source'])
    destination = _regular(root, request['destination'])
    if not source.is_relative_to(base) or not destination.is_relative_to(base):
        raise StateError('Оба документа должны находиться в одном пакете')
    if kind == 'requirement':
        if any('/specs/' not in str(p) or p.name != 'spec.md' for p in (source, destination)):
            raise StateError('Требование перемещается между спецификациями пакета')
    elif kind == 'task':
        from .task_files import files
        tracked = files(root, change)
        if source not in tracked or destination not in tracked:
            raise StateError('Оба файла задач должны отслеживаться схемой')
        if match := re.match(r'^(\d+)\.', request['section']):
            if request['id'].split('.')[0] != match[1]:
                raise StateError('Группа назначения должна соответствовать номеру задачи')
    elif source != base / 'acceptance/qa-plan.md' or destination != source:
        raise StateError('Проверка перемещается между разделами плана QA')
    source_name, dest_name = (p.relative_to(root).as_posix() for p in (source, destination))
    all_files = _sources(root)
    originals = {p.relative_to(root).as_posix():p.read_bytes() for p in all_files}
    if source_name not in originals or dest_name not in originals:
        raise StateError('Документ вне охвата проверки')
    start, end, raw = _locate(source, kind, request['id'])
    # A generated marker immediately before the next heading belongs to that
    # next resource, not to the requirement being moved.
    if kind == 'requirement' and end > start and re.fullmatch(r'\s*<!-- spydell:resource:[0-9a-f]{64}:[A-Za-z0-9.-]+ -->\s*', raw[end-1]):
        end -= 1
    if kind == 'task':
        indent = len(raw[start]) - len(raw[start].lstrip())
        while end < len(raw) and (not raw[end].strip() or len(raw[end]) - len(raw[end].lstrip()) > indent):
            end += 1
    if start and re.fullmatch(r'\s*<!-- spydell:resource:[0-9a-f]{64}:[A-Za-z0-9.-]+ -->\s*', raw[start-1]):
        start -= 1
    block = ''.join(raw[start:end])
    if source != destination:
        block_defs, block_uses, block_explicit = _reference_labels(block)
        source_defs, source_uses, _ = _reference_labels(''.join(raw[:start] + raw[end:]))
        dest_defs, dest_uses, _ = _reference_labels(originals[dest_name].decode('utf-8'))
        if (block_explicit - block_defs or (block_uses - block_defs) & source_defs
            or block_defs & (source_uses | dest_defs | dest_uses)):
            raise StateError('Ссылка по метке выходит за границы переносимой записи или конфликтует в назначении; сначала преобразуйте её в прямую')
    anchors = {links.slug(m[2].rstrip('#').strip()) for line in block.splitlines() if (m := links.TITLE.match(line))}
    anchors.update(re.findall(r'<a\s+id=["\']([^"\']+)["\']\s*></a>', block))
    if not anchors:
        raise StateError('У записи нет постоянного адреса; сначала добавьте его через редактирование')
    source_text = originals[source_name].decode('utf-8')
    for anchor in anchors:
        if not links.address(source_name, source_text, list(links.parse(source_name, source_text)), anchor):
            raise StateError(f'Адрес записи неоднозначен: {anchor}')
    block, outbound = _rewrite(block, dest_name, source_name, dest_name, anchors, moved=True)
    del raw[start:end]
    texts = {name:data.decode('utf-8') for name, data in originals.items()}
    texts[source_name] = ''.join(raw)
    # Locate the insertion section after removing the record, including same-file moves.
    with tempfile.TemporaryDirectory(prefix='spydell-move-') as name:
        tmp = Path(name) / 'doc.md'
        tmp.write_text(texts[dest_name], encoding='utf-8', newline='')
        doc = texts[dest_name]
        section_start, insert = _section(tmp, doc, request['section'])
    target = texts[dest_name].splitlines(keepends=True)
    if kind == 'qa':
        accepted = [
            ['id', 'роль', 'предусловие', 'действия', 'ожидаемый результат', 'наблюдение', 'сценарий', 'исполнитель'],
            ['id', 'role', 'preconditions', 'actions', 'expected result', 'observed by', 'scenario', 'executor'],
        ]
        tables = []
        for i in range(section_start, insert - 1):
            columns = [c.strip().casefold() for c in target[i].strip().strip('|').split('|')]
            if columns in accepted and re.fullmatch(r'\|[ :|\-]+\|\s*', target[i+1]):
                last = i + 2
                while last < insert and target[last].lstrip().startswith('|'):
                    if not QA.match(target[last]):
                        raise StateError('Некорректная строка таблицы проверок')
                    last += 1
                tables.append(last)
        if len(tables) != 1:
            raise StateError('Нужна одна таблица проверок с ожидаемыми столбцами')
        insert = tables[0]
    newline = '\r\n' if '\r\n' in doc else '\n'
    if insert and not target[insert-1].endswith(('\n', '\r')):
        target[insert-1] += newline
    if block and not block.endswith(('\n', '\r')):
        block += newline
    target.insert(insert, block)
    texts[dest_name] = ''.join(target)
    inbound = []
    for name in sorted(texts):
        texts[name], refs = _rewrite(texts[name], name, source_name, dest_name, anchors)
        inbound.extend(refs)
    matrix_name = f'openspec/changes/{change}/acceptance/spec-matrix.md'
    matrix_changes = []
    if kind == 'requirement' and matrix_name in texts:
        before_matrix = texts[matrix_name]
        texts[matrix_name] = _move_matrix(before_matrix, request['id'], base, source, destination)
        matrix_changes = [{'path':matrix_name, 'line':i, 'old':old, 'new':new}
                          for i, (old, new) in enumerate(zip(before_matrix.splitlines(), texts[matrix_name].splitlines()), 1)
                          if old != new]
    dest_text = texts[dest_name]
    for anchor in anchors:
        if not links.address(dest_name, dest_text, list(links.parse(dest_name, dest_text)), anchor):
            raise StateError(f'Адрес после переноса неоднозначен: {anchor}')
    changes = [(name, before, texts[name]) for name, before in originals.items() if texts[name].encode() != before]
    version = hashlib.sha256(json.dumps([request, [(n, hashlib.sha256(b).hexdigest()) for n, b in sorted(originals.items())]], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return {'version':version, 'id':request['id'], 'source':source_name, 'destination':dest_name,
            'anchors':sorted(anchors), 'inbound':inbound, 'outbound':outbound,
            'matrix_changes':matrix_changes,
            'changed':[n for n, _, _ in changes],
            'scope':'Прямые ссылки и определения ссылок Markdown в docs, openspec и README.md; остальные виды и файлы не проверены.'}, changes


def run(project, request, version=None):
    root = project.planning
    if version is None:
        result, _ = _prepare(root, request)
        result['applied'] = False
        return result
    folder = _lock_folder(root)
    fd = os.open(folder / '.resources.lock', os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise StateError('Недоступная блокировка проекта')
        fcntl.flock(fd, fcntl.LOCK_EX)
        pending(folder)
        result, changes = _prepare(root, request)
        if version != result['version']:
            raise StateError('Документы изменились после просмотра; повторите просмотр')
        current, _ = _prepare(root, request)
        if current['version'] != version:
            raise StateError('Документы изменились во время проверки; повторите просмотр')
        commit(root, changes)
        result['applied'] = True
        return result
    finally:
        os.close(fd)
