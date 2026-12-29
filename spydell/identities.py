"""Export generated identities and compare independently acquired project snapshots."""

import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

from .question_resources import MARKER as QUESTION_MARKER
from .domain import MARK, QA, TASK
from .state import StateError

FORMAT = 'spydell-identities/v1'
REQUIREMENT = re.compile(r'^###\s+Requirement:\s*([A-Za-z]+\d+)(?=\s|$)', re.I)
QUESTION = re.compile(r'^###\s+(R\d+_Q\d+)\s*$', re.I)


def _lineage(root):
    try:
        def git(*args):
            return subprocess.run(['git', *args], cwd=root, stdin=subprocess.DEVNULL,
                                  env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'},
                                  text=True, capture_output=True, timeout=10, check=True).stdout.strip()
        if git('rev-parse', '--is-shallow-repository') != 'false':
            return [], None
        roots = git('rev-list', '--max-parents=0', 'HEAD').splitlines()
        top = Path(git('rev-parse', '--show-toplevel')).resolve()
        location = root.relative_to(top).as_posix()
        return (sorted(roots), location) if roots and all(re.fullmatch(r'[0-9a-f]{40,64}', item) for item in roots) else ([], None)
    except (OSError, ValueError, subprocess.SubprocessError):
        return [], None


def _files(folder, root, issues):
    if not folder.exists() and not folder.is_symlink():
        return []
    if folder.is_symlink() or folder.resolve() != folder or not folder.is_dir():
        issues.append(f'Недоступная область {folder.relative_to(root)}')
        return []
    found = []
    def failed(error):
        issues.append(f'Каталог не прочитан: {error.filename}')
    for directory, dirs, names in os.walk(folder, followlinks=False, onerror=failed):
        base = Path(directory)
        for name in list(dirs):
            path = base / name
            if path.is_symlink():
                issues.append(f'Ссылка не проверена: {path.relative_to(root)}')
                dirs.remove(name)
            elif name == 'archive' and base == root / 'openspec/changes':
                dirs.remove(name)
        for name in names:
            path = base / name
            if path.suffix != '.md':
                continue
            if path.is_symlink() or path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
                issues.append(f'Недоступный документ: {path.relative_to(root)}')
                continue
            found.append(path)
            if len(found) > 20000:
                raise StateError('Слишком много документов для проверки идентификаторов')
    return sorted(found)


def _visible(lines):
    fence = None
    comment = False
    for number, line in enumerate(lines):
        if comment:
            if '-->' in line:
                comment = False
            continue
        match = re.match(r'^\s*(`{3,}|~{3,})', line)
        if match:
            if fence is None:
                fence = match[1]
            elif match[1][0] == fence[0] and len(match[1]) >= len(fence) and not line[match.end():].strip():
                fence = None
            continue
        if fence is None:
            # Resource markers are standalone comments or part of a QA row.
            # Other comments may contain examples, not real records.
            start = line.find('<!--')
            if start >= 0 and not (QUESTION_MARKER.search(line) or MARK.search(line)):
                comment = '-->' not in line[start + 4:]
                line = line[:start]
            yield number, line


def scan(root):
    issues, records = [], []
    paths = _files(root / 'docs/.spydell', root, issues) + _files(root / 'openspec/changes', root, issues)
    for path in paths:
        relative = path.relative_to(root).as_posix()
        try:
            if path.stat().st_size > 5_000_000:
                issues.append(f'Слишком большой документ: {relative}')
                continue
            lines = path.read_text(encoding='utf-8').splitlines()
        except (OSError, UnicodeError):
            issues.append(f'Нельзя прочитать {relative}')
            continue
        visible = dict(_visible(lines))
        raw_markers = sum(len(QUESTION_MARKER.findall(line)) + len(MARK.findall(line)) for line in lines)
        visible_markers = sum(len(QUESTION_MARKER.findall(line)) + len(MARK.findall(line)) for line in visible.values())
        if raw_markers != visible_markers:
            issues.append(f'{relative} — служебные метки скрыты разметкой')
        for i, line in visible.items():
            for marker in QUESTION_MARKER.finditer(line):
                previous = QUESTION.match(visible.get(i - 1, ''))
                if not previous or previous[1].casefold() != marker[2].casefold():
                    issues.append(f'{relative}:{i+1} — метка вопроса без заголовка')
                    continue
                records.append({'namespace':'question', 'id':marker[2].upper().rsplit('_Q', 1)[1],
                                'creation':marker[1], 'source':f'{relative}:{i+1}'})
            for marker in MARK.finditer(line):
                parts = relative.split('/')
                if len(parts) < 4 or parts[:2] != ['openspec', 'changes']:
                    issues.append(f'{relative}:{i+1} — метка вне пакета')
                    continue
                change, code = parts[2], marker[2]
                if relative.endswith('/tasks.md'):
                    following = TASK.match(visible.get(i + 1, ''))
                    namespace = 'task:' + change
                elif relative.endswith('/acceptance/qa-plan.md'):
                    following = QA.match(line)
                    namespace = 'qa:' + change
                elif '/specs/' in relative and relative.endswith('/spec.md'):
                    following = next((REQUIREMENT.match(visible.get(j, '')) for j in (i+1, i+2)
                                      if REQUIREMENT.match(visible.get(j, ''))), None)
                    namespace = 'requirement'
                else:
                    issues.append(f'{relative}:{i+1} — неизвестная область метки')
                    continue
                if not following or following[1].casefold() != code.casefold():
                    issues.append(f'{relative}:{i+1} — метка без совпадающей записи')
                    continue
                records.append({'namespace':namespace, 'id':code.upper(), 'creation':marker[1],
                                'source':f'{relative}:{i+1}'})
    groups = defaultdict(list)
    for item in records:
        groups[item['namespace'], item['id']].append(item)
    for key, items in groups.items():
        if len(items) > 1:
            issues.append(f'Повтор назначенного ID {key[0]}:{key[1]}')
    return records, issues


def export(project):
    root = project.planning
    records, issues = scan(root)
    lineage, project_path = _lineage(root)
    if not lineage:
        issues.append('Происхождение Git не подтверждено; сравнение не докажет общий проект')
    return {'format':FORMAT, 'lineage':lineage, 'project_path':project_path, 'records':sorted(records, key=lambda x:(x['namespace'],x['id'],x['source'])),
            'complete':not issues, 'issues':issues,
            'scope':'Только метки ресурсов и вопросов, созданных утилитой; старые записи и архивы не проверены.'}


def _manifest(value):
    if not isinstance(value, dict) or value.get('format') != FORMAT or not isinstance(value.get('records'), list) or len(value['records']) > 20000:
        raise StateError('Некорректная ведомость идентификаторов')
    lineage = value.get('lineage')
    if not isinstance(lineage, list) or any(not isinstance(x, str) or not re.fullmatch(r'[0-9a-f]{40,64}', x) for x in lineage):
        raise StateError('Некорректное происхождение Git')
    groups = defaultdict(list)
    for row in value['records']:
        if not isinstance(row, dict) or set(row) != {'namespace', 'id', 'creation', 'source'}:
            raise StateError('Некорректная запись ведомости')
        if (not all(isinstance(row[k], str) and 0 < len(row[k]) <= 500 for k in row)
            or not re.fullmatch(r'[0-9a-f]{64}', row['creation'])
            or not re.fullmatch(r'(?:question|requirement|task:[A-Za-z0-9_.-]+|qa:[A-Za-z0-9_.-]+)', row['namespace'])
            or not re.fullmatch(r'[A-Za-z0-9.-]+', row['id'])):
            raise StateError('Некорректный ID или область')
        groups[row['namespace'], row['id']].append(row)
    location = value.get('project_path')
    if location is not None and (not isinstance(location, str) or not location or Path(location).is_absolute() or '..' in Path(location).parts):
        raise StateError('Некорректный путь проекта в Git')
    return lineage, location, groups


def compare(left, right):
    a_lineage, a_location, a = _manifest(left)
    b_lineage, b_location, b = _manifest(right)
    issues = []
    if not a_lineage or not a_location or not b_location or a_lineage != b_lineage or a_location != b_location:
        issues.append('Общее происхождение Git не подтверждено')
    if left.get('complete') is not True or right.get('complete') is not True:
        issues.append('Одна или обе ведомости неполны')
    conflicts = []
    for key in sorted(a.keys() | b.keys()):
        aa, bb = a.get(key, []), b.get(key, [])
        tokens = {x['creation'] for x in aa + bb}
        if len(aa) > 1 or len(bb) > 1 or (aa and bb and len(tokens) > 1):
            conflicts.append({'namespace':key[0], 'id':key[1], 'left':[x['source'] for x in aa],
                              'right':[x['source'] for x in bb]})
    return {'conflicts':conflicts, 'issues':issues, 'complete':not issues,
            'safe_to_merge': False if conflicts else None,
            'scope':'Только созданные утилитой метки; отсутствие конфликта не подтверждает безопасность объединения.'}
