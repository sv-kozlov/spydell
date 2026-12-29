#!/usr/bin/env python3
"""Install Spydell skills without a plugin manager and add the Spydell schemas to OpenSpec (user level or project)."""

import argparse
import hashlib
import json
import os
import re
import shutil
import shlex
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def tree_hashes(path):
    """Return file hashes without accepting symbolic links."""
    if path.is_symlink():
        raise ValueError(f"Symbolic link is not an install target: {path}")
    if path.is_file():
        return {"": hashlib.sha256(path.read_bytes()).hexdigest()}
    if not path.is_dir():
        return None
    result = {}
    for entry in sorted(path.rglob("*")):
        if entry.is_symlink():
            raise ValueError(f"Symbolic link inside install target: {entry}")
        if entry.is_file():
            result[entry.relative_to(path).as_posix()] = hashlib.sha256(entry.read_bytes()).hexdigest()
    return result



def merge_config(path):
    """Add Spydell guidance while retaining the project's existing settings."""
    try:
        import yaml
    except ImportError as error:
        raise ValueError("Project setup needs PyYAML: python -m pip install -r requirements.txt") from error
    base = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    incoming = yaml.safe_load((ROOT / "openspec/config.example.yaml").read_text(encoding="utf-8"))
    superseded = yaml.safe_load((ROOT / "openspec/superseded.yaml").read_text(encoding="utf-8"))
    superseded = {normalize(item) for item in superseded}
    if base is None:
        base = {}
    if not isinstance(base, dict):
        raise ValueError(f"Project config must be a mapping: {path}")
    base.setdefault("schema", incoming["schema"])
    context = base.get("context", "")
    if not isinstance(context, str):
        raise ValueError("Existing context must be a string")
    addition = incoming["context"].strip()
    # Spydell context is one paragraph appended after a blank line, so an earlier wording is a whole paragraph.
    parts = context.split("\n\n")
    stale = [part for part in parts if part.strip() != addition and normalize(part) in superseded]
    dropped = [("context", part) for part in stale]
    context = "\n\n".join(part for part in parts if part not in stale)
    if addition not in context:
        context = "\n\n".join(part for part in [context.strip(), addition] if part) + "\n"
    base["context"] = context
    rules = base.setdefault("rules", {})
    operations = base.setdefault("operations", {})
    if not isinstance(rules, dict) or not isinstance(operations, dict):
        raise ValueError("Existing rules and operations must be mappings")
    for name, additions in incoming["rules"].items():
        dropped += [(f"rules.{name}", item) for item in merge_list(rules, name, additions, superseded)]
    for name, additions in incoming["operations"].items():
        operation = operations.setdefault(name, {})
        if not isinstance(operation, dict):
            raise ValueError(f"Existing operation {name} must be a mapping")
        dropped += [
            (f"operations.{name}.guidance", item)
            for item in merge_list(operation, "guidance", additions["guidance"], superseded)
        ]
    for location, item in dropped:
        print(f"Superseded entry removed from {location}: {normalize(item)[:72]}...")
    return yaml.safe_dump(base, allow_unicode=True, sort_keys=False, width=110).encode("utf-8")


def merge_list(mapping, key, additions, superseded):
    """Add missing guidance in Spydell order, drop earlier Spydell wording and keep user-defined rules."""
    values = mapping.setdefault(key, [])
    if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
        raise ValueError(f"Existing {key} must be a list of strings")
    dropped = [item for item in values if item not in additions and normalize(item) in superseded]
    values[:] = [item for item in values if item not in dropped]
    for index, item in enumerate(additions):
        if item in values:
            continue
        # Insert before the next Spydell entry already present, so an upgrade keeps the order of a fresh install.
        later = next((addition for addition in additions[index + 1:] if addition in values), None)
        values.insert(values.index(later) if later else len(values), item)
    return dropped


def normalize(text):
    """Collapse whitespace so YAML folding differences do not affect comparison."""
    return " ".join(text.split())


def user_schemas_dir():
    """Resolve OpenSpec's user-level schema directory the same way the CLI does."""
    if os.environ.get("XDG_DATA_HOME"):
        base = Path(os.environ["XDG_DATA_HOME"])
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    else:
        base = Path.home() / ".local" / "share"
    return base / "openspec" / "schemas"


METHODS = ("ai-agents", "evaluator", "systems", "triz", "unslop")


def check_library(skills):
    """Stop before backup if a required method, link or metric definition is missing."""
    methods = skills / "spydell/references/methods"
    index = (methods / "index.md").read_text(encoding="utf-8")
    for method in METHODS:
        link = f"{method}/guide.md"
        if index.count(f"]({link})") != 1 or not (methods / link).is_file():
            raise ValueError(f"Missing or ambiguous method: {method}")
    metrics = (methods / "metrics.md").read_text(encoding="utf-8")
    tree = re.search(r"^## (?:Metric tree|Дерево метрик)\n(.*?)(?=^## |\Z)", metrics, re.M | re.S)
    fields = "evaluator/references/detailed/product-metrics.md"
    if not tree or f"]({fields})" not in tree[1]:
        raise ValueError("Missing metric definition link")
    definition = (methods / fields).read_text(encoding="utf-8").casefold()
    for term, legacy in (("formula", "формул"), ("denominator", "знаменател"),
                         ("measurement window", "окно измерения")):
        if term not in definition and legacy not in definition:
            raise ValueError(f"Incomplete metric definition: {term}")
    for page in methods.rglob("*.md"):
        for link in re.findall(r"\]\(([^)#\s]+)", page.read_text(encoding="utf-8")):
            if "://" not in link and not (page.parent / link).is_file():
                raise ValueError(f"Missing reference in {page}: {link}")


# Only unmodified retired trees from 8f19a51 can be removed automatically.
LEGACY = {
    "ai-agents": "fe95d63784d667be3ffb1de0f1174f0acd0335b376f663a2f56b3e88ed5246c2",
    "evaluator": "76a7f782f184ba3316a49b7014974400f2619acc423aa003678a45d1a418b7d8",
    "systems": "843507288d4576bfcf49c5680f6faf077aff08d83a77d68a3eeab8a31b35b353",
    "triz": "77236a1f9380f02d51cc05b5c6a793c0529a38699e8561ec0ec7c334c409af50",
    "unslop": "baaff78a8e1ae734631c6ab831e3bcd89c52eb2d2e87fb4c2ce85a0081d766c9"
}


def retirements(args):
    legacy = []
    for method in METHODS:
        old = args.skills_dir.expanduser().absolute() / f"spydell-{method}"
        if not (old.exists() or old.is_symlink()):
            continue
        if not args.replace or method not in args.retire:
            raise ValueError(f"Legacy skill {old}. Use a separate, empty --skills-dir or review --retire.")
        baseline = tree_hashes(old)
        actual = hashlib.sha256(json.dumps(baseline, sort_keys=True).encode()).hexdigest()
        if actual != LEGACY[method]:
            raise ValueError(f"Modified legacy skill: {old}")
        legacy.append((None, old, f"skills/{old.name}", baseline, None))
    if legacy:
        from spydell.migration import scan
        roots = args.check_root + ([args.project] if args.project else [])
        report = scan(roots, consumers=args.consumer, coverage_confirmed=args.coverage_confirmed,
                      isolated=args.isolation_verified, isolation_verified=args.isolation_verified)
        if not report["ready"]:
            raise ValueError("Migration blocked: " + ", ".join(report["blockers"]))
    return legacy


def workspace(target, backup):
    return target.parent / f".{target.name}.{backup.name}.transition"


def publish(source, target, backup, before, after):
    """Complete the copy outside the destination, then exchange whole trees."""
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = workspace(target, backup)
    stage.mkdir(mode=0o700)
    new, old = stage / "new", stage / "old"
    try:
        if isinstance(source, bytes):
            new.write_bytes(source)
            if before is not None:
                new.chmod(target.stat().st_mode & 0o777)
        elif source is not None and source.is_file():
            shutil.copy2(source, new)
            if before is not None:
                new.chmod(new.stat().st_mode & target.stat().st_mode & 0o777)
        elif source is not None:
            shutil.copytree(source, new)
        if tree_hashes(new) != after or tree_hashes(target) != before:
            raise ValueError(f"Concurrent modification: {target}")
        if before is not None:
            target.rename(old)
        if source is not None:
            new.rename(target)
    except BaseException:
        if old.exists() and not (target.exists() or target.is_symlink()):
            old.rename(target)
        if not old.exists():
            shutil.rmtree(stage)
        raise
    # Leave the displaced tree untouched if a concurrent edit reached it.
    if tree_hashes(old) != before:
        raise ValueError(f"Conflict: preserve {stage} and compare {target}")
    shutil.rmtree(stage)


def restore_plan(args, candidates):
    if not re.fullmatch("[0-9a-f]{32}", args.restore):
        raise ValueError("Use the backup ID from the install report")
    backup = args.backup_dir.expanduser().resolve() / args.restore
    manifest = backup / "restore-map.json"
    if manifest.resolve() != manifest:
        raise ValueError("Unexpected link in backup path")
    allowed = {label: target for _, target, label in candidates}
    if not args.project_only:
        for method in METHODS:
            name = "spydell-" + method
            allowed["skills/" + name] = args.skills_dir.expanduser().absolute() / name
    result = []
    for item in json.loads(manifest.read_text(encoding="utf-8")):
        label = item["label"]
        if label not in allowed or item["target"] != str(allowed[label]):
            raise ValueError("Backup scope differs from selected targets")
        target = allowed.pop(label)
        saved = backup / label
        if saved.resolve() != saved or tree_hashes(saved) != item["before"]:
            raise ValueError(f"Backup changed: {label}")
        current = tree_hashes(target)
        if current == item["before"]:
            continue
        interrupted = (current is None and item["before"] is not None
                       and tree_hashes(workspace(target, backup) / "old") == item["before"])
        if current != item["after"] and not interrupted:
            raise ValueError(f"Conflict after install: {target}")
        source = None if item["before"] is None else saved
        result.append((source, target, label, current, item["before"]))
    return result


def portable_skill(source, staging):
    """Keep local manuals in the same backup and rollback unit as the main skill."""
    entry = source / "SKILL.md"
    if source.is_symlink() or entry.is_symlink():
        raise ValueError(f"Symbolic link in source skill: {source}")
    if source.name != "spydell" and "](../../docs/reader.md" not in entry.read_text(encoding="utf-8"):
        return source
    target = staging / source.name
    shutil.copytree(source, target, symlinks=True)
    tree_hashes(target)  # Reject links before rewriting any staged file.
    if source.name == "spydell":
        manuals = target / "docs"
        manuals.mkdir()
        testing = sorted(p.name for p in (ROOT / "docs").glob("testing*.md"))
        for name in ("reader.md", "mcp-access.md", "review.md", "dashboard-data.md", *testing):
            original = ROOT / "docs" / name
            if original.resolve() != original or not original.is_file():
                raise ValueError(f"Missing or linked manual: {original}")
            text = original.read_text(encoding="utf-8").replace("](../skills/", "](../../")
            # Source-only references are not part of an offline skills installation.
            text = re.sub(r"\[([^]\n]+)\]\((\.\./INSTALL\.md|\.\./evals/[^)]+|experience\.md|"
                          r"architecture/spydell/README\.md|product-map\.md|\.\./(?:tests|spydell)/[^)]+)[^)]*\)",
                          r"\1 (в исходниках `\2`)", text)
            (manuals / name).write_text(text, encoding="utf-8")
        for folder in ("assets", "references"):
            for file in (target / folder).glob("*.md"):
                text = file.read_text(encoding="utf-8")
                local = re.sub(r"\]\(\.\./\.\./\.\./docs/((?:reader|review|dashboard-data)\.md)", r"](../docs/\1", text)
                if local != text:
                    file.write_text(local, encoding="utf-8")
    else:
        file = target / "SKILL.md"
        text = file.read_text(encoding="utf-8").replace("](../../docs/reader.md", "](../spydell/docs/reader.md")
        text = text.replace("](../../docs/testing", "](../spydell/docs/testing")
        file.write_text(text, encoding="utf-8")
    return target


def main():
    with tempfile.TemporaryDirectory(prefix="spydell-stage-") as staging:
        _install(Path(staging))


def _install(staging):
    """Build an install plan, back up changed targets, and apply it."""
    parser = argparse.ArgumentParser(description=__doc__)
    default_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    parser.add_argument("--skills-dir", type=Path, default=default_home / "skills")
    parser.add_argument("--project", type=Path, help="Existing project; copy schemas and merge OpenSpec config")
    parser.add_argument("--user-schema", action="store_true",
                        help="Install the schemas once at OpenSpec user level; --project then merges config only")
    parser.add_argument("--schema-dir", type=Path, help="User-level schema directory (default: OpenSpec's)")
    parser.add_argument("--project-only", action="store_true", help="Do not install global Spydell skills")
    parser.add_argument("--replace", action="store_true", help="Back up and replace differing skill/schema directories")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--backup-dir", type=Path, default=Path.home() / ".spydell-backups")
    parser.add_argument("--retire", action="append", default=[], choices=METHODS)
    parser.add_argument("--check-root", type=Path, action="append", default=[])
    parser.add_argument("--consumer", type=Path, action="append", default=[])
    parser.add_argument("--coverage-confirmed", action="store_true")
    parser.add_argument("--isolation-verified", action="store_true")
    parser.add_argument("--restore", help="Restore selected targets from a verified backup ID")
    args = parser.parse_args()
    if args.retire and (args.project_only or args.restore):
        parser.error("--retire cannot be combined with --project-only or --restore")
    if args.project_only and not (args.project or args.user_schema):
        parser.error("--project-only requires --project or --user-schema")
    if args.schema_dir and not args.user_schema:
        parser.error("--schema-dir requires --user-schema")
    schema_sources = sorted(path for path in (ROOT / "openspec/schemas").iterdir() if path.is_dir())
    candidates = []
    if not args.project_only:
        # Do not silently mix the old callable skills with the new method library.
        check_library(ROOT / "skills")
        if not args.restore:
            candidates.extend(retirements(args))
        for entrypoint in sorted((ROOT / "skills").glob("*/SKILL.md")):
            source = entrypoint.parent if args.restore else portable_skill(entrypoint.parent, staging)
            candidates.append((source, args.skills_dir.expanduser().absolute() / source.name, f"skills/{source.name}"))
    if args.user_schema:
        for schema_source in schema_sources:
            user_target = (args.schema_dir or user_schemas_dir()).expanduser().absolute() / schema_source.name
            if user_target.is_symlink() and user_target.resolve() == schema_source.resolve():
                print(f"Schema is linked to this clone: {user_target}")
            else:
                candidates.append((schema_source, user_target, f"user-schema/{schema_source.name}"))
    if args.project:
        project = args.project.expanduser().resolve()
        if not project.is_dir():
            parser.error("--project must name an existing directory")
        for schema_source in schema_sources:
            project_schema = project / "openspec/schemas" / schema_source.name
            if not args.user_schema:
                candidates.append((schema_source, project_schema, f"schema/{schema_source.name}"))
            elif project_schema.exists():
                print(f"Note: a project copy of the schema overrides the user-level one: {project_schema}")
        config = project / "openspec/config.yaml"
        if (project / "openspec/config.yml").exists():
            if config.exists():
                raise ValueError("Both config.yaml and config.yml exist; resolve the ambiguity first")
            config = project / "openspec/config.yml"
        if config.is_symlink():
            raise ValueError(f"Config is a symbolic link: {config}")
        if args.restore:
            candidates.append((None, config, "config"))
        else:
            baseline = tree_hashes(config)
            merged = merge_config(config)
            candidates.append((merged, config, "config", baseline, {"": hashlib.sha256(merged).hexdigest()}))
    if args.restore:
        candidates = restore_plan(args, candidates)
    plan = []
    snapshots = {}
    for source, target, label, *verified in candidates:
        resolved_target = target.resolve()
        if resolved_target.is_relative_to(ROOT) or ROOT.is_relative_to(resolved_target):
            raise ValueError(f"Install target overlaps the distribution: {target}")
        current = tree_hashes(target)
        expected = None if source is None else {"": hashlib.sha256(source).hexdigest()} if isinstance(source, bytes) else tree_hashes(source)
        if verified and verified != [current, expected]:
            raise ValueError(f"Concurrent modification during planning: {target}")
        if any(resolved_target.is_relative_to(other) or other.is_relative_to(resolved_target)
               for other in snapshots):
            raise ValueError("Overlapping install targets")
        snapshots[resolved_target] = current, expected
        if current == expected:
            continue
        if current is not None and not isinstance(source, bytes) and not (args.replace or args.restore):
            raise ValueError(f"Existing files differ: {target}; use --replace to back up and replace them")
        plan.append((source, target, label))
    def next_step():
        if args.project and not args.restore and not args.dry_run:
            command = shlex.join(["spydell", "--root", str(project), "init"])
            print(f"Проверить модели и права без записи — {command} --inspect")
            print(f"Настроить исполнение и ревью — {command}")

    if not plan:
        print("Already installed; no changes")
        next_step()
        return
    for source, target, _ in plan:
        verb = "Retire" if source is None else "Install"
        print(f"{'Would ' if args.dry_run else ''}{verb}: {target}")
    if args.dry_run:
        return
    backup = args.backup_dir.expanduser().resolve() / uuid.uuid4().hex
    for _, target, _ in plan:
        if backup.is_relative_to(target):
            raise ValueError("Backup directory must be outside all installation targets")
    backup.mkdir(mode=0o700, parents=True)
    original = []
    for _, target, label in plan:
        saved = backup / label
        before, after = snapshots[target.resolve()]
        original.append({"target": str(target), "backup": label if target.exists() else None,
                         "label": label, "before": before, "after": after})
        if target.exists():
            saved.parent.mkdir(parents=True, exist_ok=True)
            if target.is_dir():
                shutil.copytree(target, saved)
            else:
                shutil.copy2(target, saved)
        if tree_hashes(saved) != before:
            raise ValueError(f"Target changed during backup: {target}")
    (backup / "restore-map.json").write_text(json.dumps(original, indent=2) + "\n", encoding="utf-8")
    touched = []
    try:
        for source, target, label in plan:
            before, after = snapshots[target.resolve()]
            publish(source, target, backup, before, after)
            touched.append((target, backup / label, before, after))
        for target, _, _, after in touched:
            if tree_hashes(target) != after:
                raise ValueError(f"Verification failed: {target}")
    except BaseException as error:
        conflicts = []
        for target, saved, before, after in reversed(touched):
            try:
                if tree_hashes(target) != after or tree_hashes(saved) != before:
                    conflicts.append(str(target))
                    continue
                source = None if before is None else saved
                publish(source, target, backup, after, before)
            except (OSError, ValueError):
                conflicts.append(str(target))
        if conflicts:
            raise ValueError(f"Rollback conflict; compare with {backup}: {conflicts}") from error
        raise
    print(f"Installed {len(plan)} targets. Backup and restore map: {backup}")
    next_step()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
