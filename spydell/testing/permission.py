"""Private, opt-in local runner for reviewed standalone adapters (REQ9)."""

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

from .history import home, policy, scope
from .plan import digest
from .schema import fields, mapping, refs, relative, require, text
from .store import local


_REQUEST = "change revision build suite environment request_id"
_PROFILE = (
    "schema scope operation revision build versions channels actor suite environment "
    "target resource runners setup cleanup isolation network adapter sha256 python "
    "timeout_seconds output_bytes"
)


def _approved(project):
    try:
        config = mapping(policy(project), "policy")
    except AttributeError as exc:
        raise ValueError("invalid policy") from exc
    grant = config.get("run")
    require(grant, "permission_denied")
    fields(grant, "run", "profile digest")
    profile = grant["profile"]
    require(isinstance(profile, dict) and "isolation" in profile, "runner_unavailable")
    fields(
        profile, "profile", _PROFILE, "variables", ids="actor resource", texts="build"
    )
    require(grant["digest"] == digest(profile), "profile_changed")
    versions = mapping(profile["versions"], "profile.versions")
    require(versions, "missing_versions")
    for version in versions.values():
        text(version, "profile.versions")
    builds = mapping(config.get("builds"), "builds")
    require(builds.get(profile["build"]) == versions, "version_mismatch")
    return profile


def _profile(project, state, args, channel):
    fields(args, "test_run", _REQUEST, texts=_REQUEST)
    require(state["mode"] == "v2", "missing_plan")
    require(args["change"] == state["change"], "change_mismatch")
    require(args["revision"] == state["revision"], "revision_mismatch")
    profile = _approved(project)
    require(profile["schema"] == "spydell.runner/v1", "profile.schema")
    require(profile["scope"] == scope(project, state), "profile.scope")
    require(profile["operation"] == "run", "profile.operation")
    refs(profile["channels"], "profile.channels", ("cli", "mcp"))
    require(channel in profile["channels"], "channel_denied")
    for key in ("build", "revision", "environment", "suite"):
        require(profile[key] == args[key], "profile." + key)
    require(
        profile["isolation"] == "reviewed_python"
        and profile["python"] == str(Path(sys.executable).resolve())
        and os.name == "posix",
        "runner_unavailable",
    )
    require(profile["network"] == "local", "profile.network")
    for key, limit in (("timeout_seconds", 3600), ("output_bytes", 8_000_000)):
        value = profile[key]
        require(type(value) is int and 0 < value <= limit, "profile." + key)
    return profile


def _environment(profile):
    names = profile.get("variables", [])
    require(isinstance(names, list), "profile.variables")
    env = {}
    for name in names:
        require(
            isinstance(name, str)
            and re.fullmatch(r"SPYDELL_ADAPTER_[A-Z][A-Z_0-9]*", name)
            and name in os.environ,
            "profile.variables",
        )
        env[name] = os.environ[name]
    return env


def _selection(state, profile):
    catalog = state["catalog"]
    env = profile["environment"]
    target = catalog["environments"].get(env)
    require(target, "unknown_environment")
    for value in (profile["target"], target["target"]):
        require(value not in ("remote", "shared"), "external_lease_required")
        require(value == "lab", "target_denied")
    resource = profile["resource"]
    require(target.get("exclusive", resource) == resource, "resource_mismatch")
    rules = catalog["suites"].get(profile["suite"])
    require(rules, "unknown_suite")
    rows = [
        row
        for row in state["obligations"]
        if row["rule"] in rules
        and row["environment"] == env
        and row["executor"] == "runner"
    ]
    require(rows, "no_runnable_checks")
    runners, setup, cleanup = set(), [], []
    for row in rows:
        check = state["plan"]["checks"][row["check_id"]]
        binding = catalog["bindings"][check["binding"]]
        runners.add(binding["runner"])
        if row["case"]:
            card = state["cards"][row["case"]]
            for name in card["preconditions"]:
                fixture = catalog["fixtures"][name]
                require(fixture["resource"] == resource, "setup.resource")
                setup.append(fixture["setup"])
            finish = catalog["cleanups"][card["cleanup"]]
            require(finish["resource"] == resource, "cleanup.resource")
            cleanup.append(finish["runner"])
    require(profile["runners"] == sorted(runners), "runner_denied")
    require(profile["setup"] == list(dict.fromkeys(setup)), "setup_denied")
    require(profile["cleanup"] == list(dict.fromkeys(cleanup)), "cleanup_denied")
    return rows


def _read_script(path, expected):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "snapshot_unavailable")
        data = stream.read(4_000_001)
    require(
        0 < len(data) <= 4_000_000 and hashlib.sha256(data).hexdigest() == expected,
        "snapshot_unavailable",
    )
    return data


def check_snapshot(grant):
    """Call immediately before each launch, including cleanup."""
    profile = _approved(grant["_project"])
    require(digest(profile) == grant["digest"], "profile_changed")
    path = grant["snapshot"]
    try:
        require(
            path.resolve() == path
            and not (path.stat().st_mode | path.parent.stat().st_mode) & 0o222,
            "snapshot_unavailable",
        )
        _read_script(path, grant["sha256"])
    except OSError as exc:
        raise ValueError("snapshot_unavailable") from exc


@contextmanager
def authorize(project, state, args, channel):
    """Prepare a private snapshot without starting a process. Never log the grant."""
    profile = _profile(project, state, args, channel)
    rows = _selection(state, profile)
    env = _environment(profile)
    relative(profile["adapter"], "profile.adapter")
    with tempfile.TemporaryDirectory(dir=home(project)) as folder:
        source = Path(folder) / "source"
        cwd = Path(folder) / "output"
        snapshot = source / "adapter.py"
        try:
            source.mkdir(mode=0o700)
            cwd.mkdir(mode=0o700)
            script = local(project.root, profile["adapter"])
            snapshot.write_bytes(_read_script(script, profile["sha256"]))
            snapshot.chmod(0o400)
            source.chmod(0o500)
        except OSError as exc:
            raise ValueError("snapshot_unavailable") from exc
        try:
            grant = dict(
                profile,
                digest=digest(profile),
                _project=project,
                rows=rows,
                snapshot=snapshot,
                cwd=cwd,
                env=env,
                argv=(profile["python"], "-I", "-S", "-B", str(snapshot)),
            )
            check_snapshot(grant)
            yield grant
        finally:
            source.chmod(0o700)
