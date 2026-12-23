"""Checked project files and the resource lock shared by all document writers."""

import fcntl
import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .state import StateError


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


def _atomic(path, original, result):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise StateError('Недоступный или неоднозначный документ')
    fd, name = tempfile.mkstemp(prefix='.resource-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            os.fchmod(out.fileno(), stat.S_IMODE(info.st_mode))
            out.write(result.encode('utf-8'))
            out.flush()
            os.fsync(out.fileno())
        # External editors do not participate in project_lock. Check after the slow fsync.
        current = path.lstat()
        if (not os.path.samestat(info, current) or current.st_nlink != 1
                or current.st_mode != info.st_mode or path.read_bytes() != original):
            raise StateError('Документ изменился во время записи; повторите')
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _lock_folder(root):
    """Initialize shared local lock storage without following directory symlinks."""
    parent = root / 'docs'
    if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
        raise StateError('Каталог docs недоступен или неоднозначен')
    parent.mkdir(exist_ok=True)
    folder = parent / '.spydell'
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise StateError('Каталог блокировки недоступен или неоднозначен')
    folder.mkdir(exist_ok=True)
    if folder.resolve() != folder:
        raise StateError('Каталог блокировки недоступен или неоднозначен')
    return folder


@contextmanager
def project_lock(root):
    folder = _lock_folder(root)
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(folder / ".resources.lock", flags, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise StateError("Недоступная блокировка проекта")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield folder
    finally:
        os.close(fd)
