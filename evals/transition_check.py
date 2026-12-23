"""Rehearse V6 on three disposable OpenSpec workspaces, without touching project files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
from spydell import migration
from spydell.doctor import SKILLS
from spydell.graph import analyze
from spydell.state import identifier, task_paragraph


def snapshot(root):
    paths = [root / "AGENTS.md", root / "CLAUDE.md", root / "openspec"]
    result = {}
    for path in paths:
        for p in [path, *path.rglob("*")]:
            if p.is_symlink() or (p.exists() and not p.is_file() and not p.is_dir()):
                raise ValueError(f"Unverified project link or special file: {p.name}")
            if p.is_file():
                result[p.relative_to(root)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def run(root, *cmd):
    result = subprocess.run(
        cmd,
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=45,
        env={
            **os.environ,
            "OPENSPEC_TELEMETRY": "0",
            "DO_NOT_TRACK": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    return result.stdout


def inspect(root, name):
    report = json.loads(
        run(root, "openspec", "instructions", "apply", "--change", name, "--json")
    )
    assert Path(report["root"]["path"]).resolve() == root
    assert report["state"] == "ready" and report["progress"]["complete"] > 0
    # Group headings and child bullets can carry dependencies absent from apply.
    graph = analyze(report["tasks"], directory=root / "openspec/changes" / name)
    assert not graph["issues"] and graph["ready"], graph["issues"]
    return graph, report["tasks"]


def advance(root, name):
    graph, tasks = inspect(root, name)
    first = graph["ready"][0]
    change = root / "openspec/changes" / name
    path = change / "tasks.md"
    lines = path.read_text().splitlines(keepends=True)
    for row in tasks:
        number = row["description"].split()[0]
        n = row["line"] - 1
        assert Path(row["sourcePath"]).resolve() == path
        done, description, stop = task_paragraph(lines, n + 1)
        assert description == row["description"] and done == row["done"]
        end = stop - 1
        if number == first:
            lines[n] = lines[n].replace("[ ]", "[x]", 1)
        if graph["mode"] == "legacy":
            parents = ", ".join(graph["dependencies"][number]) or "— нет"
            lines[end] = lines[end].rstrip() + f" Зависит от {parents}.\n"
    path.write_text(
        "".join(lines) + f"\n- [ ] 999.1 Контроль восстановления. Зависит от {first}.\n"
    )
    spec = next((change / "specs").rglob("spec.md"))
    content = spec.read_text()
    content, n = re.subn(r"(?m)^(#### Scenario: .+)$", r"\1 (Q65)", content, count=1)
    assert n == 1
    spec.write_text(content)
    after, _ = inspect(root, name)
    assert first in after["done"] and "999.1" in after["ready"]
    return after


def exercise(project, name, original, base, cli, mode, temp):
    root = temp / "project"
    for path in original:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(project / path, root / path)
    assert original == snapshot(root)
    assert not (root / "openspec/store.yaml").exists()
    scope = dict(isolated=True, isolation_verified=True)
    target = temp / "installation"
    skills = target / "skills"
    backup = temp / "backups"
    cmd = [
        sys.executable,
        "-B",
        SOURCE / "install.py",
        "--skills-dir",
        skills,
        "--backup-dir",
        backup,
    ]
    if mode == "plugin":
        for folder in ("skills", ".claude-plugin", ".codex-plugin"):
            shutil.copytree(base / folder, target / folder)
    else:
        run(
            temp,
            sys.executable,
            "-B",
            base / "install.py",
            "--skills-dir",
            skills,
            "--backup-dir",
            backup,
        )
    assert (skills / "spydell-triz/SKILL.md").is_file()
    rules = root / "AGENTS.md"
    with rules.open("a") as out:
        out.write("\n## Q65\n$spydell-triz\n")
    initial, _ = inspect(root, name)

    def replace(key):
        (row,) = [
            i
            for i in migration.scan([root], **scope)["findings"]
            if i["path"] == "AGENTS.md" and i["old"] == "$spydell-triz"
        ]
        report = migration.apply(
            [root], [row["id"]], compatible=[row["id"]], backup=temp / key, **scope
        )
        assert report["ready"], report["blockers"]
        return row["replacement"]

    new = replace("interrupted")
    # Fail between changing a project instruction and activating new skills.
    assert not (skills / "spydell/references/methods/triz/guide.md").exists()
    user_edit = "\nСохранить правку владельца Q65.\n"
    valid = rules.read_text() + user_edit
    rules.write_text(valid.replace(new, "owner replacement"))
    current = advance(root, name)
    changed = snapshot(root)
    try:
        migration.rollback([root], temp / "interrupted", **scope)
    except ValueError:
        pass
    else:
        raise AssertionError("Owner conflict missed")
    assert snapshot(root) == changed
    # The fixture simulates the owner resolving this one conflict.
    rules.write_text(valid)
    migration.rollback([root], temp / "interrupted", **scope)
    assert user_edit in rules.read_text() and inspect(root, name)[0] == current
    after = snapshot(root)
    for i in range(2):
        replace(f"links-{i}")
        if mode == "plugin":
            target.rename(temp / "previous")
            for folder in ("skills", ".claude-plugin", ".codex-plugin"):
                shutil.copytree(SOURCE / folder, target / folder)
        else:
            flags = ["--replace", "--isolation-verified", "--check-root", root]
            for slug in migration.METHODS:
                flags.extend(["--retire", slug])
            output = run(temp, *cmd, *flags)
            backup_id = Path(output.strip().splitlines()[-1].split(": ")[-1]).name
        installed = {path.parent.name for path in skills.glob("*/SKILL.md")}
        assert installed == set(SKILLS), installed.symmetric_difference(SKILLS)
        assert (skills / "spydell/references/methods/triz/guide.md").is_file()
        assert inspect(root, name)[0] == current
        # Progress made with the new installation active must survive rollback too.
        if i == 0:
            package = root / "openspec/changes" / name
            tasks = package / "tasks.md"
            text = tasks.read_text()
            assert text.count("- [ ] 999.1 ") == 1
            tasks.write_text(
                text.replace("- [ ] 999.1 ", "- [x] 999.1 ")
                + "\n- [ ] 999.2 Проверить доказательство. Зависит от 999.1.\n"
            )
            proof = package / "acceptance/q65-evidence.md"
            proof.parent.mkdir(exist_ok=True)
            proof.write_text("999.1 выполнена на копии кандидата.\n")
            current = inspect(root, name)[0]
            assert "999.1" in current["done"] and "999.2" in current["ready"]
            updated = snapshot(root)
            updated[Path("AGENTS.md")] = after[Path("AGENTS.md")]
            after = updated
        checked = json.loads(run(root, cli, "check", "dependencies", "--change", name))
        assert (
            not checked["authorized"]
            and checked["dependencies"] == current["dependencies"]
        )
        if mode == "plugin":
            target.rename(temp / f"candidate-{i}")
            (temp / "previous").rename(target)
        else:
            run(temp, *cmd, "--restore", backup_id)
        migration.rollback([root], temp / f"links-{i}", **scope)
        assert (skills / "spydell-triz/SKILL.md").is_file()
        assert snapshot(root) == after and inspect(root, name)[0] == current
    assert snapshot(project) == original
    return dict(
        mode=mode,
        files=len(original),
        original_unchanged=True,
        cycles=2,
        initial_ready=initial["ready"],
        initial_done=len(initial["done"]),
        restored_done=len(current["done"]),
        new_ready=current["ready"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case",
        nargs=3,
        action="append",
        required=True,
        metavar=("PROFILE", "ROOT", "CHANGE"),
    )
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--cli", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__ or sorted(item[0] for item in args.case) != [
        "contract",
        "system",
        "user",
    ]:
        parser.error("Provide exactly three different profiles and enable assertions")
    for profile, path, name in args.case:
        project = Path(path).resolve(strict=True)
        original = snapshot(project)
        for mode in ("installer", "plugin"):
            with tempfile.TemporaryDirectory() as tmp:
                row = exercise(
                    project,
                    identifier(name),
                    original,
                    args.base.resolve(),
                    args.cli.absolute(),
                    mode,
                    Path(tmp).resolve(),
                )
                print(json.dumps({"profile": profile, **row}), flush=True)


if __name__ == "__main__":
    main()
