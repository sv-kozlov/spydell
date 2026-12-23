"""Allocate question identifiers and write a question to its project map."""

import fcntl
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from . import links, trace
from .state import StateError

CODE = re.compile(r'\bR(\d+)_Q(\d+)\b', re.I)
NUMBER = re.compile(r'№\s*(\d+)')
NEXT = re.compile(r'(Следующий свободный номер\s*[—:-]\s*)(\d+)', re.I)
MARKER = re.compile(r'<!-- spydell:question:([0-9a-f]{64}):(R\d+_Q\d+) -->')
RANGE = re.compile(r'(?:№\s*|R\d+_Q)(\d+)(?:\s*[-–—…]\s*(?:№\s*|(?:R\d+_)?Q)(\d+)|[-–—…](\d+))', re.I)


def _regular(root, relative):
    p = Path(relative)
    if p.is_absolute() or '..' in p.parts or '\0' in relative:
        raise StateError('Нужен относительный путь внутри проекта')
    path = root / p
    if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
        raise StateError(f'Недоступный или неоднозначный файл: {relative}')
    return path


def _markdown_files(root, folder):
    """Scan the entire bounded history without silently skipping linked directories."""
    def failed(error):
        raise StateError(f'Нельзя прочитать историю: {error.filename}')
    files = []
    for current, dirs, names in os.walk(folder, followlinks=False, onerror=failed):
        for name in dirs:
            if (Path(current) / name).is_symlink():
                raise StateError(f'Ссылка в истории: {Path(current) / name}')
        for name in names:
            if (Path(current) / name).is_symlink():
                raise StateError(f'Ссылка в истории: {Path(current) / name}')
            if name.endswith('.md'):
                path = Path(current) / name
                files.append(_regular(root, path.relative_to(root).as_posix()))
    return sorted(files)


def _reference(root, map_path, ref):
    if not isinstance(ref, dict) or set(ref) != {'label', 'target', 'type'}:
        raise StateError('Ссылка требует label, target и type')
    label, target, kind = (ref[k] for k in ('label', 'target', 'type'))
    if not all(isinstance(v, str) and v.strip() for v in (label, target, kind)):
        raise StateError('Пустое поле ссылки')
    if kind not in {'rule', 'req', 'evid', 'nav'}:
        raise StateError('Неизвестный тип ссылки')
    if re.search(r'[\[\]\\\n\r]|<!--|-->', label):
        raise StateError('Недопустимая подпись ссылки')
    if any(c in target for c in '<>\n\r'):
        raise StateError('Недопустимый адрес ссылки')
    if target.startswith(('https://', 'http://')):
        url = urlsplit(target)
        if not url.hostname or url.username or url.password:
            raise StateError('Проверьте внешний адрес ссылки')
        return f'[{label}](<{target}> "spydell:{kind}")', False
    name, separator, anchor = target.partition('#')
    if not name or (separator and not anchor):
        raise StateError('Нужен локальный путь и при необходимости якорь')
    path = _regular(root, name)
    data = path.read_text(encoding='utf-8')
    fragments = list(links.parse(name, data))
    if not links.address(name, data, fragments, anchor):
        raise StateError(f'Раздел не найден или неоднозначен: {target}')
    relative = os.path.relpath(path, map_path.parent).replace(os.sep, '/')
    destination = relative + ('#' + anchor if separator else '')
    return f'[{label}](<{destination}> "spydell:{kind}")', True


def _numbers(path):
    maximum = round_number = 0
    fence = None
    comment = False
    for raw in path.read_text(encoding='utf-8').splitlines():
        text = raw.strip()
        if fence:
            if text.startswith(fence) and not text.strip(fence[0]):
                fence = None
        elif comment or text.startswith('<!--'):
            comment = '-->' not in text
        elif match := re.match(r'```+|~~~+', text):
            fence = match[0]
    if fence or comment:
        raise StateError(f'Незакрытый блок или комментарий в {path}')
    for _, text in trace._lines(path):
        for r, q in CODE.findall(text):
            round_number = max(round_number, int(r))
            maximum = max(maximum, int(q))
        for number in NUMBER.findall(text):
            maximum = max(maximum, int(number))
        for first, explicit_last, bare_last in RANGE.findall(text):
            last = explicit_last or bare_last
            if int(last) < int(first) or int(last) - int(first) > 10000:
                raise StateError(f'Проверьте диапазон номеров в {path}')
            maximum = max(maximum, int(last))
        for _, number in NEXT.findall(text):
            maximum = max(maximum, int(number) - 1)
    if maximum > 1_000_000 or round_number > 1_000_000:
        raise StateError(f'Проверьте номера в {path}')
    return maximum, round_number


def record(project, map_name, text, references=()):
    """Record one question, retaining the single-question response format."""
    result = record_batch(project, map_name, [{'text': text, 'references': references}])
    item = result['questions'][0]
    return {**item, 'complete': result['complete'], 'issues': result['issues'],
            **({'sources': result['sources']} if 'sources' in result else {})}


def record_batch(project, map_name, questions):
    """Allocate a single round for a batch under the project-wide lock."""
    root = project.planning
    map_path = _regular(root, map_name)
    map_name = map_path.relative_to(root).as_posix()
    folder = root / 'docs/.spydell'
    if folder.resolve() != folder or not folder.is_dir() or not map_path.is_relative_to(folder):
        raise StateError('Карта должна находиться в docs/.spydell')
    if not isinstance(questions, list) or not 1 <= len(questions) <= 30:
        raise StateError('Нужны от одного до 30 вопросов')
    for item in questions:
        if not isinstance(item, dict) or set(item) - {'text', 'references'} or 'text' not in item:
            raise StateError('Каждый вопрос требует text и необязательные references')
        text, refs = item['text'], item.get('references', [])
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise StateError('Нужен текст вопроса до 12000 символов')
        if re.search(r'(?m)^\s*#{1,3}\s|^\s*(?:```|~~~)|<!--|-->', text):
            raise StateError('Заголовки, блоки кода и комментарии недопустимы в вопросе')
        if any(links.occurrences(text)):
            raise StateError('Передайте ссылки отдельными объектами references')
        if not isinstance(refs, (list, tuple)) or len(refs) > 30:
            raise StateError('Проверьте список ссылок')
    lock_path = folder / '.resources.lock'
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StateError('Недоступная блокировка проекта')
        fcntl.flock(fd, fcntl.LOCK_EX)
        from .transaction import pending
        pending(folder)
        map_path = _regular(root, map_name)
        original = map_path.read_bytes()
        document = original.decode('utf-8')
        prepared, issues = [], []
        for item in questions:
            resolved = [_reference(root, map_path, ref) for ref in item.get('references', [])]
            rendered = [link for link, _ in resolved]
            if any(not ok for _, ok in resolved):
                issues = ['Внешние ссылки записаны, их доступность и содержание не проверены']
            key = hashlib.sha256(json.dumps([map_name, item['text'].strip(), rendered], ensure_ascii=False,
                                            sort_keys=True).encode()).hexdigest()
            prepared.append((item['text'].strip(), rendered, key))
        existing = {}
        visible_lines = dict(trace._lines(map_path))
        seen_codes = set()
        for marker in MARKER.finditer(document):
            number = document.count('\n', 0, marker.start()) + 1
            header = visible_lines.get(number - 1, '')
            if (header != f'### {marker[2]}' or marker[1] in existing or marker[2].casefold() in seen_codes
                or not links.address(map_name, document, list(links.parse(map_name, document)), links.slug(marker[2]))):
                raise StateError('Повтор служебной метки вопроса')
            existing[marker[1]] = marker[2]
            seen_codes.add(marker[2].casefold())
        histories = _markdown_files(root, folder)
        if map_path not in histories:
            raise StateError('История карты не найдена')
        maximum = round_number = 0
        sources = []
        for path in histories:
            _regular(root, str(path.relative_to(root)))
            n, r = _numbers(path)
            if n or r:
                sources.append(str(path.relative_to(root)))
            maximum, round_number = max(maximum, n), max(round_number, r)
        visible = list(trace._lines(map_path))
        headings = [(n, v) for n, v in visible if re.fullmatch(r'##\s+(?:Открытый фронтир|Открытые вопросы)', v)]
        if len(headings) > 1:
            raise StateError('Нужен один раздел «Открытый фронтир» или «Открытые вопросы»')
        raw_lines = document.splitlines(keepends=True)
        newline = '\r\n' if '\r\n' in document else '\n'
        if headings:
            start = headings[0][0]
            end = next((n - 1 for n, v in visible if n > start and re.match(r'^#{1,2}\s', v)), len(raw_lines))
        else:
            if raw_lines and not raw_lines[-1].endswith(('\n', '\r')):
                raw_lines[-1] += newline
            raw_lines.append(newline + '## Открытые вопросы' + newline)
            start = end = len(raw_lines)
        hints = [i for i in range(start, end) if NEXT.search(raw_lines[i])]
        if len(hints) > 1:
            raise StateError('Несколько объявлений следующего номера во фронтире')
        blocks, results = [], []
        for text, rendered, key in prepared:
            code = existing.get(key)
            created = code is None
            if created:
                maximum += 1
                code = f'R{round_number + 1}_Q{maximum}'
                existing[key] = code
                block = (f'### {code}{newline}<!-- spydell:question:{key}:{code} -->{newline}'
                         f'**Статус:** подготовлен к показу; ответ не подтверждён.{newline}'
                         f'**№{maximum}.** {text}{newline}')
                if rendered:
                    block += newline + newline.join(f'- {link}' for link in rendered) + newline
                blocks.append(newline + block + newline)
            number = int(code.rsplit('_Q', 1)[1])
            results.append({'id': code, 'number': number, 'map': map_name,
                            'link': f'{map_name}#{links.slug(code)}',
                            'status': 'prepared' if created else 'existing', 'created': created})
        if blocks:
            if hints:
                raw_lines[hints[0]] = NEXT.sub(lambda m: m[1] + str(maximum + 1), raw_lines[hints[0]])
            raw_lines.insert(end, ''.join(blocks))
            if map_path.read_bytes() != original:
                raise StateError('Карта изменилась во время записи; повторите')
            tmp_fd, tmp_name = tempfile.mkstemp(prefix='.question-', dir=map_path.parent)
            try:
                os.fchmod(tmp_fd, stat.S_IMODE(map_path.stat().st_mode))
                with os.fdopen(tmp_fd, 'wb') as out:
                    out.write(''.join(raw_lines).encode('utf-8')); out.flush(); os.fsync(out.fileno())
                os.replace(tmp_name, map_path)
            finally:
                if os.path.exists(tmp_name): os.unlink(tmp_name)
        return {'questions': results, 'complete': not issues, 'issues': issues, 'sources': sources}
    finally:
        os.close(fd)
