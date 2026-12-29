"""Owner-controlled MCP access to one working copy."""

import fcntl
import json
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from hashlib import sha256
from pathlib import Path

from .formats import decode_json
from .mcp_catalog import REGISTRY

_ERROR = "Недоступны правила MCP. Проверьте spydell mcp-access show."
_RESOURCE = REGISTRY["resource_edit"].schema["properties"]["resource"]["properties"]
_MODES = _RESOURCE["mode"]["enum"]
_KINDS = _RESOURCE["kind"]["enum"]
RULES = {
    key: key
    for key, entry in REGISTRY.items()
    if entry.tool == "execute" and key != "resource_edit"
} | {"ask": "ask"}
RULES.update(
    {
        f"resource_edit.{mode}.{kind}": "resource_edit"
        for mode in _MODES
        for kind in _KINDS
    }
)
DENIALS = set(RULES) | {"resource_edit", *(f"resource_edit.{mode}" for mode in _MODES)}


def scope(project):
    parts = [project.store]
    for root in (project.root, project.planning):
        if root.resolve(strict=True) != root or not root.is_dir():
            raise ValueError(_ERROR)
        info = root.stat()
        parts.append([str(root), info.st_dev, info.st_ino])
    return sha256(json.dumps(parts).encode()).hexdigest()


def _rule(key, args):
    if key != "resource_edit":
        return key
    resource = args.get("resource")
    if not isinstance(resource, dict):
        return None
    mode, kind = resource.get("mode"), resource.get("kind")
    if mode in _MODES and kind in _KINDS:
        return f"{key}.{mode}.{kind}"


@dataclass(frozen=True)
class Policy:
    scope: str
    mode: str = "read_only"
    allow: dict[str, str] = field(default_factory=dict)
    deny: frozenset[str] = frozenset()
    error: str | None = None
    stamp: str = "absent"

    @property
    def version(self):
        bindings = [(k, REGISTRY[RULES[k]].version) for k in sorted(self.allow)]
        return sha256(
            json.dumps([self.scope, self.stamp, self.error, bindings]).encode()
        ).hexdigest()

    @property
    def restricted(self):
        return bool(
            self.error
            or any(
                x == "resource_edit"
                or x.startswith("resource_edit.read")
                or (x in REGISTRY and REGISTRY[x].effect == "read")
                for x in self.deny
            )
        )

    def allowed(self, key, args):
        if key in ("catalog", "show_interview", "test_run"):
            # test_run continues through the runner's independent policy.
            return True
        entry = REGISTRY.get(key)
        rule = _rule(key, args)
        if not entry or not rule or self.error:
            return False
        if any(rule == x or rule.startswith(x + ".") for x in self.deny):
            return False
        if key in ("resources.preview", "resources.apply"):
            for resource in args.get("resources", []):
                if not isinstance(resource, dict) or resource.get("kind") not in _KINDS:
                    return False
                kind = resource["kind"]
                if self.deny & {"resource_edit", "resource_edit.read", f"resource_edit.read.{kind}"}:
                    return False
                if key == "resources.apply" and self.deny & {
                    "resources.preview", "resource_edit.update", f"resource_edit.update.{kind}"
                }:
                    return False
        if key == "task.complete" and self.deny & {"resource_edit.update", "resource_edit.update.task"}:
            return False
        if visibility(self, key, args) == "deny":
            return False
        effect = entry.access(args)
        if effect == "read":
            return True
        return effect == "write" and (
            self.mode == "full"
            or (self.mode == "custom" and self.allow.get(rule) == entry.version)
        )


def batch_kinds(allowed, key):
    return [kind for kind in _KINDS if allowed(key, {"resources": [{"kind": kind}]})]


def effective(policy):
    result = set()
    for rule, key in RULES.items():
        args = {}
        if key == "resource_edit":
            _, mode, kind = rule.split(".")
            args = {"resource": {"mode": mode, "kind": kind}}
        if key in ("resources.preview", "resources.apply"):
            if batch_kinds(policy.allowed, key):
                result.add(rule)
        elif policy.allowed(key, args):
            result.add(rule)
    return result


def describe(policy):
    """Report the project's access without disclosing local policy storage."""
    if policy.error:
        return dict(mode="invalid", denied=[])
    info = dict(mode=policy.mode, denied=sorted(policy.deny))
    if policy.mode == "custom":
        info["write"] = sorted(effective(policy) - effective(preview(policy, "mode", "read_only")))
    return info


def preview(policy, action, target):
    if action == "mode":
        return replace(policy, mode=target)
    if target not in (RULES if action == "allow" else DENIALS):
        raise ValueError("Неизвестное правило. Проверьте spydell mcp-access show.")
    allow = policy.allow.copy()
    allow.pop(target, None)
    deny = policy.deny - {target}
    mode = policy.mode
    if action == "allow":
        entry = REGISTRY[RULES[target]]
        allow[target] = entry.version
        if mode == "read_only" and (
            entry.effect == "write" or target.startswith("resource_edit.update.")
        ):
            mode = "custom"
    if action == "deny":
        deny = deny | {target}
    return replace(policy, mode=mode, allow=allow, deny=deny)


def _parse(identity, raw, stamp):
    data = decode_json(raw)
    if (
        not isinstance(data, dict)
        or set(data) != {"version", "scope", "mode", "allow", "deny"}
        or type(data["version"]) is not int
        or data["version"] != 1
        or data["scope"] != identity
        or data["mode"] not in ("custom", "read_only", "full")
    ):
        raise ValueError(_ERROR)
    allow, deny = data["allow"], data["deny"]
    if (
        not isinstance(allow, dict)
        or not set(allow) <= RULES.keys()
        or not all(
            isinstance(v, str) and re.fullmatch("[0-9a-f]{16}", v)
            for v in allow.values()
        )
        or not isinstance(deny, list)
        or not all(isinstance(v, str) for v in deny)
        or len(set(deny)) != len(deny)
        or not set(deny) <= DENIALS
    ):
        raise ValueError(_ERROR)
    return Policy(identity, data["mode"], allow, frozenset(deny), stamp=stamp)


_BASE = Path(".local/state/spydell/mcp/access")


@contextmanager
def _directory(project, *, create=False):
    """Use directory handles, including for the final file and lock."""
    try:
        home = Path.home().resolve(strict=True)
    except FileNotFoundError as exc:
        raise ValueError(_ERROR) from exc
    folder = home / _BASE
    for root in (project.root, project.planning):
        if folder.is_relative_to(root) or root.is_relative_to(folder):
            raise ValueError(_ERROR)
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open(home, flags)
    try:
        for part in _BASE.parts:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            mask = 0o077 if part == "access" else 0o022
            if info.st_uid != os.getuid() or info.st_mode & mask:
                raise ValueError(_ERROR)
        yield fd
    finally:
        os.close(fd)


def _file(directory, name, flags):
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=directory)
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
        or info.st_mode & 0o077
    ):
        os.close(fd)
        raise ValueError(_ERROR)
    return fd


def _read(directory, identity):
    try:
        fd = _file(directory, identity + ".json", os.O_RDONLY)
    except FileNotFoundError:
        return Policy(identity)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError(_ERROR)
        stamp = f"{info.st_ino}:{info.st_ctime_ns}:{sha256(raw).hexdigest()}"
    return _parse(identity, raw.decode("utf-8"), stamp)


def load(project):
    identity = ""
    try:
        identity = scope(project)
        try:
            with _directory(project) as directory:
                return _read(directory, identity)
        except FileNotFoundError:
            return Policy(identity)
    except (OSError, ValueError, RecursionError):
        return Policy(identity, error=_ERROR)


@contextmanager
def _locked(project):
    """Acquire after the project lock. Never retain this lock during confirmation."""
    identity = scope(project)
    with _directory(project, create=True) as directory:
        fd = _file(directory, identity + ".lock", os.O_RDWR | os.O_CREAT)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            if identity != scope(project):
                raise ValueError(_ERROR)
            try:
                policy = _read(directory, identity)
            except (OSError, ValueError, RecursionError):
                policy = Policy(identity, error=_ERROR)
            yield policy, directory
        finally:
            os.close(fd)


@contextmanager
def locked(project):
    """Hold the owner lock through the local effect."""
    with _locked(project) as (policy, _):
        yield policy


def save(project, before, after, *, resolve_project):
    """Replace only the snapshot confirmed by the owner."""
    raw = (
        json.dumps(
            {
                "version": 1,
                "scope": after.scope,
                "mode": after.mode,
                "allow": after.allow,
                "deny": sorted(after.deny),
            },
            sort_keys=True,
        )
        + "\n"
    )
    _parse(before.scope, raw, "pending")
    with _locked(project) as (current, directory):
        if (
            current.error
            or current.version != before.version
            or scope(resolve_project()) != before.scope
        ):
            raise ValueError("Настройки изменились. Проверьте spydell mcp-access show.")
        slot = os.urandom(16).hex() + ".tmp"
        fd = _file(directory, slot, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                file.write(raw)
                file.flush()
                os.fsync(file.fileno())
            if (
                scope(resolve_project()) != current.scope
                or _read(directory, current.scope).version != current.version
            ):
                raise ValueError(
                    "Настройки изменились. Проверьте spydell mcp-access show."
                )
            os.replace(
                slot,
                current.scope + ".json",
                src_dir_fd=directory,
                dst_dir_fd=directory,
            )
            os.fsync(directory)
        finally:
            try:
                os.unlink(slot, dir_fd=directory)
            except FileNotFoundError:
                pass


# Derived project views cannot separate source text, identifiers or verdicts.
# Operations on caller-supplied data (e.g. ids.compare) are independent.
_EVIDENCE = {"test.report", "report", "test.status"}
_AGGREGATES = {
    "context",
    "handoff",
    "next",
    "action",
    "readiness",
    "matrix",
    "coverage",
    "dependencies",
    "incoming",
    "move.preview",
}
_DOCUMENTS = {
    "ids.export",
    "resource_edit",
    "resource_edit.read",
    *("resource_edit.read." + kind for kind in _KINDS),
}
_QA_VIEWS = {
    "test.publish_preview",
    "test.publish",
    "test.retest",
    "test.report",
    "test.sync_preview",
    "test.sync",
    "report",
}


def visibility(policy, key, args):
    """Classify alternate views before reading a source or materializing a page."""
    if not policy.restricted or key in ("catalog", "test_run", "show_interview"):
        return "full"
    denied = policy.deny
    if key == "action" and args.get("include_matrix") and "matrix" in denied:
        return "deny"
    if key in ("dashboard.open", "history.query", "history.record", "git.diff", "knowledge"):
        # The live dashboard combines project documents, checks and usage.
        return "deny"
    if key == "task.complete" and denied & (_EVIDENCE | _DOCUMENTS | _AGGREGATES):
        return "deny"
    if key == "matrices.check" and denied & (_EVIDENCE | _DOCUMENTS | {"matrix", "coverage"}):
        return "deny"
    if key in ("resources.preview", "resources.apply") and denied & (_EVIDENCE | {"ids.export"}):
        return "deny"
    evidence = denied & _EVIDENCE
    records = denied & _DOCUMENTS
    if key == "ask" and (evidence or records or denied & _AGGREGATES):
        return "full" if args.get("source") == "guide" else "restricted"
    if key == "summary" and (
        evidence or records or denied & {"action", "coverage", "matrix", "readiness"}
    ):
        return "restricted"
    if key == "test.status" and evidence:
        return "deny" if {"case", "selection"}.intersection(args) else "status"
    if key in _AGGREGATES and (evidence or records):
        return "deny"
    if evidence and key in _QA_VIEWS:
        return "deny"
    if key == "ids.export" and records:
        return "deny"
    if key == "resource_edit":
        resource = args.get("resource", {})
        if resource.get("kind") == "qa" and evidence:
            return "deny"
        if resource.get("mode") == "update" and (
            "resource_edit.read" in denied
            or "resource_edit.read." + resource["kind"] in denied
        ):
            return "deny"
    return "full"
