"""Private, local receipts for one managed delivery.

Reserve with the client's stable thread and recipient, never with task text.
Pass project and planning roots for the storage check. Give select() ordered,
permitted keys or bind an explicit page() from the trusted response metadata.
Only confirm() after delivery to that recipient. Leaving the block cancels it.

On contention or missing history return the step link. If recovery is needed,
request the current catalog or restore the permitted context for this recipient.
Do not import another thread's history or repeat a subject action.
"""

import fcntl
import json
import os
import sqlite3
import stat
from contextlib import closing, contextmanager, suppress
from hashlib import sha256
from pathlib import Path
from time import time

from .mcp_catalog import REGISTRY

_TTL = 30 * 86400
_STATE = Path(".local/state/spydell/mcp")


def _directory(roots):
    home = Path.home().resolve(strict=True)
    folder = home / _STATE
    for root in roots:
        root = Path(root).resolve()
        if folder.is_relative_to(root) or root.is_relative_to(folder):
            raise OSError("project_state_overlap")
    if any((p / ".git").exists() for p in (folder, *folder.parents)):
        raise OSError("state_in_worktree")
    path = home
    for part in _STATE.parts:
        path /= part
        path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise OSError("private_state_required")
    return folder


def _private(path):
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
        or info.st_mode & 0o077
    ):
        os.close(fd)
        raise OSError("private_file_required")
    return fd


def _history(folder, identity, pairs=()):
    path = folder / "hints.sqlite"
    os.close(_private(path))
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=1)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS hints(
            scope TEXT NOT NULL, operation TEXT NOT NULL, version TEXT NOT NULL,
            confirmed REAL NOT NULL, PRIMARY KEY(scope, operation, version)) WITHOUT ROWID""")
        now = time()
        db.execute("DELETE FROM hints WHERE confirmed <= ?", (now - _TTL,))
        if pairs:
            db.executemany(
                """INSERT INTO hints VALUES(?,?,?,?) ON CONFLICT(scope, operation, version)
                   DO UPDATE SET confirmed = excluded.confirmed""",
                [(identity, key, version, now) for key, version in pairs],
            )
        return set(db.execute("SELECT operation, version FROM hints WHERE scope=?", (identity,)))


class _Delivery:
    def __init__(self, identity, roots):
        self._identity = identity
        self._roots = tuple(roots)
        self._fd = None
        self._pairs = None
        self._confirmed = False
        self.reason = None

    @property
    def pairs(self):
        return self._pairs or ()

    def acquire(self):
        if not self._identity:
            self.reason = "anonymous"
            return
        try:
            self._folder = _directory(self._roots)
            self._lock = self._folder / f"hint-{self._identity}.lock"
            fd = _private(self._lock)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                # A previous holder may have removed this inode between open and flock.
                if not os.path.samestat(self._lock.lstat(), os.fstat(fd)):
                    raise BlockingIOError
            except BaseException:
                os.close(fd)
                raise
            self._fd = fd
            self._known = _history(self._folder, self._identity)
        except BlockingIOError:
            self.reason = "busy"
        except (OSError, sqlite3.Error):
            self.reason = "history_unavailable"
            self.close()

    def select(self, keys, limit=3):
        """Apply the limit after filtering and deduplication."""
        if self._fd is None:
            return ()
        if self._pairs is not None or not 0 <= limit <= 3:
            raise ValueError("invalid_selection")
        offered = ((k, REGISTRY[k].version) for k in dict.fromkeys(keys))
        self._pairs = tuple(pair for pair in offered if pair not in self._known)[:limit]
        return tuple(k for k, _ in self._pairs)

    def page(self, pairs):
        """Bind exactly one explicit page, even if its descriptions were seen before."""
        if self._fd is None:
            return False
        if self._pairs is not None:
            raise ValueError("already_selected")
        return self.add_page(pairs)

    def add_page(self, pairs):
        """Merge another verified catalog response from this same pending turn."""
        if self._fd is None:
            return False
        bound = tuple((k, v) for k, v in pairs)
        if any(k not in REGISTRY or REGISTRY[k].version != v for k, v in bound):
            raise ValueError("invalid_receipt")
        self._pairs = tuple(dict.fromkeys(self.pairs + bound))
        return True

    def confirm(self):
        if self._fd is None:
            return self._confirmed
        try:
            if self.pairs:
                if _directory(self._roots) != self._folder or not os.path.samestat(
                    self._lock.lstat(), os.fstat(self._fd)
                ):
                    raise OSError("changed_state")
                _history(self._folder, self._identity, self.pairs)
            self._confirmed = True
        except (OSError, sqlite3.Error):
            self.reason = "history_unavailable"
        finally:
            self.close()
        return self._confirmed

    def close(self):
        if self._fd is not None:
            try:
                with suppress(OSError):
                    if os.path.samestat(self._lock.lstat(), os.fstat(self._fd)):
                        self._lock.unlink()
            finally:
                os.close(self._fd)
                self._fd = None


@contextmanager
def reserve(scope, session, recipient, *, client="codex", roots=()):
    """One local reservation, without a project lock or open SQLite transaction."""
    parts = (scope, client, session, recipient)
    identity = None
    if all(isinstance(value, str) and value.strip() for value in parts):
        identity = sha256(json.dumps(parts).encode()).hexdigest()
    delivery = _Delivery(identity, roots)
    try:
        delivery.acquire()
        yield delivery
    finally:
        delivery.close()
