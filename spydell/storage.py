"""Checked project files and the resource lock shared by all document writers."""

import fcntl
import os
import stat
from threading import local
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


def _sync(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _exchange(source, target, *, dir_fd=None, exclusive=False):
    """Atomically exchange names, or move to an unoccupied destination."""
    import ctypes
    import sys

    libc = ctypes.CDLL(None, use_errno=True)
    name = {'darwin': 'renameatx_np', 'linux': 'renameat2'}.get(sys.platform)
    swap = getattr(libc, name, None) if name else None
    if swap is None:
        raise StateError('Система не поддерживает атомарный обмен файлов')
    swap.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    swap.restype = ctypes.c_int
    if dir_fd is None:
        # Absolute paths ignore the directory descriptor.
        if not Path(source).is_absolute() or not Path(target).is_absolute():
            raise StateError('Для обмена нужны полные пути')
        dir_fd = -1
    # Darwin RENAME_SWAP and Linux RENAME_EXCHANGE are both 0x02.
    # RENAME_EXCL (Darwin) or RENAME_NOREPLACE (Linux).
    flags = (4 if sys.platform == "darwin" else 1) if exclusive else 2
    if swap(dir_fd, os.fsencode(source), dir_fd, os.fsencode(target), flags):
        error = ctypes.get_errno()
        raise OSError(error, f'Атомарный обмен не выполнен: {os.strerror(error)}')


def _matches(path, expected, info):
    current = path.lstat()
    return (os.path.samestat(info, current) and current.st_nlink == 1
            and current.st_mode == info.st_mode and path.read_bytes() == expected)


def _atomic(path, original, result, slot):
    """The journal owns slot even if an exception interrupts the exchange."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise StateError('Недоступный или неоднозначный документ')
    with os.fdopen(os.open(slot, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as out:
        os.fchmod(out.fileno(), stat.S_IMODE(info.st_mode))
        out.write(result)
        out.flush()
        os.fsync(out.fileno())
    _sync(slot.parent)
    if not _matches(path, original, info):
        raise StateError('Документ изменился во время записи; повторите')
    _exchange(slot, path)
    _sync(slot.parent)
    if path.parent != slot.parent:
        _sync(path.parent)
    if not _matches(slot, original, info):
        raise StateError(f'Конфликт записи {path}. Вытесненная версия сохранена в {slot}')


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


_operation = local()


@contextmanager
def locked_operation(root):
    """Reuse the outer lock for this synchronous writer, never across roots."""
    with project_lock(root) as folder:
        previous = getattr(_operation, "lease", None)
        _operation.lease = (os.getpid(), root, folder)
        try:
            yield
        finally:
            _operation.lease = previous


@contextmanager
def project_lock(root):
    lease = getattr(_operation, "lease", None)
    if lease is not None and lease[:2] == (os.getpid(), root):
        yield lease[2]
        return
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
