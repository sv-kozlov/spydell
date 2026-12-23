"""Check an explicitly scoped edit independently of the model's answer."""

import hashlib
import json
import os
import stat
from pathlib import Path


def _raise(error):
    raise error


def _snapshot(root, targets):
    """Hash the requested files only. Include ignored files and links without following them."""
    state = {}
    for folder, dirs, files in os.walk(root, onerror=_raise):
        for name in dirs + files:
            path = Path(folder) / name
            key = path.relative_to(root).as_posix()
            info = path.lstat()
            if key in targets and stat.S_ISREG(info.st_mode):
                with path.open("rb") as stream:
                    state[key] = hashlib.file_digest(stream, "sha256").hexdigest()
            elif stat.S_ISDIR(info.st_mode):
                state[key] = (info.st_mode, info.st_ino)
            else:
                state[key] = (info.st_mode, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    return state


def _strings(items):
    return isinstance(items, list) and items and all(
        isinstance(x, str) and x.strip() and "\0" not in x for x in items
    )


class SelfCheck:
    def __init__(self, root, spec):
        if (not isinstance(spec, dict) or set(spec) != {"files", "command"}
                or not _strings(spec["files"]) or not _strings(spec["command"])):
            raise ValueError("self_check требует непустые массивы files и command")
        self.root = root
        self.command = spec["command"]
        self.files = set(spec["files"])
        if len(self.files) != len(spec["files"]):
            raise ValueError("Повтор файла в self_check")
        for name in self.files:
            path = Path(name)
            if (not path.parts or path.is_absolute() or path.as_posix() != name
                    or ".." in path.parts or ".git" in path.parts
                    or any(p.is_symlink() for p in (root / path, *(root / q for q in path.parents)))):
                raise ValueError("Нужен прямой относительный путь к файлу проекта")
        self.before = _snapshot(root, self.files)
        if any(k in self.before and not isinstance(self.before[k], str) for k in self.files):
            raise ValueError("Для самопроверки нужны обычные файлы")

    def instruction(self):
        names = json.dumps(sorted(self.files), ensure_ascii=False)
        return (
            f"Сохрани правку в каждом из файлов {names}. Другие пути не меняй. "
            "После ответа Spydell сам проверит сохранённые файлы в режиме чтения. "
            "Не дублируй этот запуск и не объявляй его результат заранее. "
            "Если нужен Python для самой правки, используй python3 -B через терминал.\n"
        )

    def run(self, rpc):
        issues = []
        report = dict(status="failed", issues=issues, exit_code=None, command_sha256=hashlib.sha256(
            json.dumps(self.command, ensure_ascii=False).encode()).hexdigest())
        try:
            after = _snapshot(self.root, self.files)
            changed = {k for k in self.before.keys() | after.keys() if self.before.get(k) != after.get(k)}
            saved = {k: after[k] for k in sorted(self.files) if isinstance(after.get(k), str)}
            missing = self.files - (changed & saved.keys())
            extra = changed - self.files
            report.update(saved=saved, missing=sorted(missing), unexpected=sorted(extra))
            if missing:
                issues.append("missing_change")
            if extra:
                issues.append("out_of_scope")
            if issues:
                return report
            result = rpc.request("command/exec", dict(
                command=self.command, cwd=str(self.root), timeoutMs=60000, outputBytesCap=4096,
                sandboxPolicy=dict(type="readOnly", networkAccess=False),
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONOPTIMIZE": "0"},
            ))
            code = result.get("exitCode")
            report["exit_code"] = code
            if type(code) is not int or code != 0:
                issues.append("command_failed")
                report["diagnostic"] = (result.get("stderr") or result.get("stdout") or "")[-1024:]
            if _snapshot(self.root, self.files) != after:
                issues.append("changed_during_check")
        except (ValueError, OSError) as exc:
            issues.append("check_unavailable")
            report["diagnostic"] = str(exc)[:1024]
        if not issues:
            report["status"] = "passed"
        return report
