"""Shared boundaries for read-only project documents."""
import re
from pathlib import Path

PRIVATE = re.compile(
    r"(?:^|[-_.])(secrets?|credentials?|passwords?|passwd|private|api[-_]?key|id_rsa|env)(?:$|[-_.])",
    re.IGNORECASE,
)


def allowed(name):
    return (
        (not name.startswith(".") or name in {".spydell", ".openspec.yaml"})
        and not PRIVATE.search(name)
        and name not in {"node_modules", "vendor", "__pycache__", "dist", "build"}
    )


def safe(root, path):
    if Path(path).is_absolute() or "\x00" in path:
        return False
    current = root
    for name in Path(path).parts:
        if not allowed(name):
            return False
        current = current / name
        if current.is_symlink() or current.is_dir() and (current / ".git").exists():
            return False
    return current.is_file() and current.stat().st_nlink == 1
