"""QA Q44–47, Q64. Use a new --out outside the source tree and a trusted 0.8.0 --base.

Requires PyYAML, easement, scip-python, pip, Node.js and TypeScript (NODE_PATH).
Optionally pass --old-index /path/to/older/bin for the narrow indexing pass.
Profile choices and acceptance judgments require human review of the saved evidence.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

SYSTEM_TEMP = tempfile.gettempdir()
SOURCE = Path(__file__).resolve().parents[1]
MAIN = {"spydell", "spydell-plan", "spydell-spec", "spydell-implement", "spydell-verify"}
SPECIALISTS = {"spydell-" + s for s in (
    "grilling", "interviewer", "glossary", "roadmap", "spec-review", "qa", "ui-design", "ui-review",
    "pencil", "critic", "retro", "architecture",
)}
RETIRED = {"spydell-" + s for s in ("ai-agents", "evaluator", "systems", "triz", "unslop")}

SERVICES = """
CONT: ui
  PROJECT_REF: shop
  SERVICES: web
  PATH: client
  LABEL: Экран
  KIND: app
  DESC: Создание заказа
  MOD: Screen
    FILE: order.ts
    LABEL: Форма
    CHECK: screen
    BND: Отправляет POST /orders через шлюз
    CALL: gateway/API

CONT: gateway
  PROJECT_REF: shop
  SERVICES: gateway
  PATH: api
  LABEL: Шлюз
  KIND: service
  DESC: Публичный API
  MOD: API
    FILE: gateway.py
    LABEL: Заказы
    CHECK: gateway
    BND: Маршрутизирует POST /orders
    CALL: backend/Entry

CONT: infra
  PROJECT_REF: -
  SERVICES: queue
  PATH: deploy
  LABEL: Очередь
  KIND: store
  DESC: Задания
  MOD: Queue
    FILE: compose.yaml
    LABEL: Очередь
    BND: Принимает сообщения
    CHECK: compose

RULE: web-no-backend
  TYPE: no_dependency
  FROM: ui
  TO: backend
  BROWSER_HOSTS: localhost:9000
  WHY: Клиент обращается через шлюз.
"""


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def snapshot(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def run(cwd, *cmd, expected=0, bin_dir=None):
    env = os.environ.copy()
    if bin_dir:
        env["PATH"] = str(bin_dir) + os.pathsep + env["PATH"]
    p = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, timeout=90)
    if p.returncode != expected:
        raise RuntimeError(f"{cwd}: {cmd} returned {p.returncode}\n{p.stderr}\n{p.stdout}")
    return p.stdout


def install(source, root):
    root.mkdir(exist_ok=True)
    skills = root / "skills"
    with tempfile.TemporaryDirectory(dir=SYSTEM_TEMP) as workspace:
        options = []
        if source == SOURCE and root.name == "updated":
            # Use a project with an existing local rule outside the installation.
            (Path(workspace) / "AGENTS.md").write_text("Use Spydell.")
            options = ["--isolation-verified", "--check-root", workspace]
            for old in sorted(RETIRED):
                options.extend(["--retire", old.removeprefix("spydell-")])
        run(root, sys.executable, "-B", source / "install.py", "--skills-dir", skills, *options,
            "--backup-dir", root / "backup", "--replace")
    names = {p.parent.name for p in skills.glob("*/SKILL.md")}
    for name in names:
        header = (skills / name / "SKILL.md").read_text().split("---", 2)[1]
        assert yaml.safe_load(header)["name"] == name
    if source == SOURCE:
        assert names == MAIN | SPECIALISTS, names
    return names


def generate(skill, model, *args, expected=0):
    return run(skill, sys.executable, "-B", "scripts/generate.py", "--model", model,
               *args, expected=expected)


def sample(root, skill, original, base):
    tests = root / "tests"
    tests.mkdir()
    shutil.copyfile(base / "tests/test_architecture.py", tests / "test_architecture.py")
    run(root, sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests")
    model = root / "model.arch"
    model.write_text(original)
    before = snapshot(root)
    overview = generate(skill, model, "--map")
    context = json.loads(generate(skill, model, "--context", "backend/src/domain.py"))
    assert "backend/Entry backend/src/entry.py → backend/Domain" in overview
    assert context["used_by"] == ["backend/Entry"] and snapshot(root) == before
    generate(skill, model)
    generate(skill, model, "--check")
    out = root / "generated"
    outputs = snapshot(out)
    assert {"architecture/arch/system.arch", "likec4/orders.c4",
            "easement/backend/easement.yml"} <= outputs.keys()
    diagram = out / "likec4/orders.c4"
    diagram.write_text("changed")
    before = snapshot(root)
    generate(skill, model, "--check", expected=1)
    assert snapshot(root) == before
    return {"map": overview, "context": context, "files": outputs}


def browser(root, skill, original):
    model = root / "shop.arch"
    model.write_text(original.replace("CONT: backend", "CONT: backend\n  SERVICES: backend") + SERVICES)
    generate(skill, model)
    results = {}
    for case, url, host in (
        ("allowed", '"http://gateway/orders"', "gateway"),
        ("bypass", '"http://backend/orders"', "gateway"),
        ("dynamic", "runtimeAddress()", "gateway"),
        ("compose", '"http://gateway/orders"', "backend"),
    ):
        project = root / case
        client = project / "backend/client/order.ts"
        client.parent.mkdir(parents=True)
        client.write_text('fetch(' + url + ', {method:"POST"})\n')
        compose = project / "deploy/compose.yaml"
        compose.parent.mkdir()
        save(compose, {"services": {"web": {"environment": {"API": "http://" + host}},
                                   "gateway": {"depends_on": ["backend"]},
                                   "backend": {}, "queue": {}}})
        before = snapshot(root)
        denied = case in ("bypass", "compose")
        report = json.loads(run(skill, sys.executable, "-B", "scripts/deployment.py",
                                "--model", model, project, expected=int(denied)))
        assert before == snapshot(root)
        assert not report["evidence_gaps"] and report["browser_files"] == 1
        assert bool(report["dynamic_calls"]) == (case == "dynamic")
        assert ("gateway", "backend") in {(x["from"], x["to"]) for x in report["edges"]}
        if denied:
            violation, = report["violations"]
            assert (violation["from"], violation["to"]) == ("ui", "backend")
            evidence, = violation["sources"]
            if case == "bypass":
                assert evidence["file"] == "backend/client/order.ts" and evidence["line"] == 1
            else:
                assert evidence["service"] == "web" and evidence["environment"] == "API"
        elif case == "allowed":
            assert any(s.get("call") == "fetch" for x in report["edges"] if x["to"] == "gateway"
                       for s in x["sources"])
        results[case] = report
    return results


def profiles(root, skill, example):
    refs = skill.parent / "spydell/references"
    lead = (refs.parent / "SKILL.md").read_text()
    assert "Short path" in lead and "references/profiles.md" in lead
    assert "../spydell/references/profiles.md" in (skill.parent / "spydell-spec/SKILL.md").read_text()
    profiles_text = (refs / "profiles.md").read_text()
    assert "../../spydell-architecture/SKILL.md" in profiles_text
    direct = (skill / "SKILL.md").read_text()
    assert "without writing files" in direct and "maps from other projects" in direct
    model = root / "shop.arch"
    other = root.parent / "foreign" / "shop.arch"
    other.parent.mkdir(exist_ok=True)
    other.write_text(example.replace("Orders", "Legacy"))
    before = snapshot(root)
    foreign = generate(skill, other, "--map")
    current = generate(skill, model, "--map")
    assert other.resolve().parent != root and foreign != current
    assert "ui/Screen" not in foreign and "ui/Screen" in current
    observed = {}
    for name, module in (("direct", "ui/Screen"), ("user", "ui/Screen"),
                         ("system", "backend/Entry"), ("contract", "gateway/API")):
        if name != "direct":
            guide = refs / f"profiles-{name}.md"
            assert guide.name in profiles_text and guide.read_text()
        observed[name] = json.loads(generate(skill, model, "--context", module))
    assert observed["direct"] == observed["user"]
    assert observed["user"]["calls"] == ["gateway/API"]
    assert observed["contract"]["calls"] == ["backend/Entry"]
    assert observed["system"]["used_by"] == ["gateway/API"]
    assert snapshot(root) == before
    return {"foreign_map": foreign, "current_map": current, "contexts": observed}


def imports(root, old_index):
    """Observe actual database operations as well as static edges."""
    results = {}
    config = root / "generated/easement/backend"
    roles = ("owner", "reader")
    for case in ("allowed", "reverse", "missing", "narrow", "before", "shift", "replace", "extend"):
        project = root / "imports" / case
        shutil.copytree(config, project)
        src = project / "src"
        src.mkdir()
        (src / "entry.py").write_text("marker = 1\n")
        if case == "allowed":
            (src / "entry.py").write_text("from domain import marker\n")
            code = "marker = 1\n"
        elif case == "reverse":
            code = "from entry import marker\n"
        elif case == "missing":
            code = "from missing_adapter import marker\n"
        else:
            if case == "narrow":
                save(project / "pyrightconfig.json", {"include": ["src/entry.py"]})
            allowed = roles if case == "extend" else roles[:1]
            code = "# Новая подпись\n\n" if case == "shift" else ""
            code += f"""import sqlite3

def handle(role):
    if role in {allowed!r}:
        db = sqlite3.connect(':memory:')
        db.set_trace_callback(print)
        db.execute('SELECT 1')
        db.close()
"""
            if case == "replace":
                code = """def handle(role):
    if role == 'owner':
        save_audit()

def save_audit():
    import sqlite3
    db = sqlite3.connect(':memory:')
    db.set_trace_callback(print)
    db.execute('CREATE TABLE audit(id)')
    db.close()
"""
        (src / "domain.py").write_text(code)
        before = snapshot(project)
        if case == "before":
            explanation = run(project, "easement", "explain", "src/domain.py")
            (root / "explain.txt").write_text(explanation)
        passed = case in ("allowed", "missing", "narrow")
        report = json.loads(run(project, "easement", "check", "--no-cache", "--no-baseline",
                                "--format", "json", expected=int(not passed),
                                bin_dir=old_index if case == "narrow" else None))
        assert report["passed"] == passed and report["legalized"] == 0
        assert report["stats"]["unmapped_files"] == 0
        gaps = report["evidence_gaps"]
        if case in ("missing", "narrow"):
            kind = "unresolved_imports" if case == "missing" else "uncovered"
            assert any(g["kind"] == kind and "src/domain.py" in g["files"] for g in gaps)
        else:
            assert not gaps and report["stats"]["files"] == 2
        if case == "allowed":
            assert report["stats"]["internal_deps"] == 1
        if not passed:
            v, = report["violations"]
            assert v["from"] == "domain" and v["file"] == "src/domain.py"
            if case == "reverse":
                assert v["to"] == "entry"
            else:
                assert v["target"] == "sqlite3"
        traces = {}
        if "import sqlite3" in code:
            for role in roles:
                traces[role] = run(src, sys.executable, "-B", "-c",
                                   f"from domain import handle; handle({role!r})").strip()
        assert snapshot(project) == before
        results[case] = {"report": report, "sql": traces, "files": before}
    old = results["before"]
    assert {p for p, h in old["files"].items() if results["narrow"]["files"][p] != h} == {
        "pyrightconfig.json"}
    assert old["report"]["violations"][0]["line"] != results["shift"]["report"]["violations"][0]["line"]
    assert old["sql"] == results["shift"]["sql"] == {"owner": "SELECT 1", "reader": ""}
    assert results["replace"]["sql"] == {"owner": "CREATE TABLE audit(id)", "reader": ""}
    assert results["extend"]["sql"] == {"owner": "SELECT 1", "reader": "SELECT 1"}
    # Keep only the relevant evidence for each manual acceptance decision.
    save(root / "no-base.json", {"after": results["shift"]})
    save(root / "release.json", {"before": old, "after": results["shift"],
                                 "required": "easement check must pass before release"})
    return results


def guides(root, cli):
    """Verify which instructions the installed CLI actually supplies."""
    traces = {}
    for key, action, question in (
        ("user", "spec", "Пользовательский профиль. Экран обходит шлюз"),
        ("system", "spec", "Системный профиль. Сервисы обходят шлюз"),
        ("contract", "spec", "Контрактный профиль. Публичный POST /orders"),
        ("debt", "verify", "Архитектурный долг"),
        ("spacing", "implement", "Поправить отступ у кнопки по действующему токену"),
    ):
        report = json.loads(run(root, cli, "--root", root, "ask", question, "--source", "guide",
                                "--action", action, "--budget", "40000"))
        assert report["complete"] and not report["authorized"]
        pages = {Path(h["path"]).name for h in report["hits"]}
        for hit in report["hits"]:
            text = hit["text"]
            assert text in (SOURCE / hit["path"]).read_text()
            # Standalone installation relocates exactly these two CLI manuals.
            for name in ("reader.md", "review.md"):
                link = f"](../../../docs/{name}"
                if link in text:
                    manual = root / "skills/spydell/docs" / name
                    assert manual.is_file() and manual.resolve() == manual
                    text = text.replace(link, f"](../docs/{name}")
            assert text in (root / hit["path"]).read_text()
        if key == "spacing":
            assert pages == {"entry.md", "execution.md"}
        elif key == "debt":
            assert any("## Architectural debt" in h["text"] for h in report["hits"])
        else:
            assert {"profiles.md", f"profiles-{key}.md"} <= pages
            assert any("../../spydell-architecture/SKILL.md" in h["text"] for h in report["hits"])
        traces[key] = {"question": question, "pages": sorted(pages), "authorized": report["authorized"]}
    save(root / "guides.json", traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--old-index", type=Path)
    parser.add_argument("--cli", type=Path, help="Installed candidate spydell executable")
    args = parser.parse_args()
    base, out = args.base.resolve(), args.out.resolve()
    if not __debug__ or out.is_relative_to(SOURCE) or out.is_relative_to(base):
        parser.error("Use a new directory outside both trees and enable assertions")
    assert json.loads((base / ".codex-plugin/plugin.json").read_text())["version"] == "0.8.0"
    out.mkdir()
    temp = out / "tmp"
    temp.mkdir()
    os.environ.update(HOME=str(out), TMPDIR=str(temp), PIP_DISABLE_PIP_VERSION_CHECK="1")
    older = args.old_index.resolve() if args.old_index else None
    versions = {name: run(out, name, "--version").strip()
                for name in ("node", "easement", "scip-python")}
    versions["narrow"] = run(out, "scip-python", "--version", bin_dir=older).strip()
    versions["typescript"] = run(out, "node", "-p", "require('typescript').version").strip()
    save(out / "versions.json", versions)
    print(versions, flush=True)
    original = (base / "skills/spydell-architecture/assets/model.arch").read_text()
    for mode in ("base", "clean", "updated"):
        root = out / mode
        if mode == "updated":
            assert RETIRED <= install(base, root)
        names = install(base if mode == "base" else SOURCE, root)
        skill = root / "skills/spydell-architecture"
        assert original == (skill / "assets/model.arch").read_text()
        info = sample(root, skill, original, base)
        services = root / "services"
        services.mkdir()
        info["browser"] = browser(services, skill, original)
        info["imports"] = imports(root, older)
        save(root / "evidence.json", info)
        if mode == "base":
            reference = info
        else:
            assert info == reference, mode
            save(root / "profiles.json", profiles(services, skill, original))
            guide = root / "skills/spydell/references/verification.md"
            assert "## Architectural debt" in guide.read_text()
            if args.cli:
                guides(root, args.cli.resolve())
        print(mode, sorted(names), len(info["files"]), "generated files", flush=True)
    assert snapshot(out / "clean/skills") == snapshot(out / "updated/skills")


if __name__ == "__main__":
    main()
