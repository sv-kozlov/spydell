"""Project Compose and browser calls into a temporary Easement graph."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import yaml

home = Path(__file__).resolve().parent
gen = home / "generated"
policies = gen / "easement"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def command(cmd, cwd, violation=False):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)
    if p.returncode not in ((0, 1) if violation else (0,)):
        raise RuntimeError(f"{cmd[0]} in {cwd}: {p.stderr[:1200]} {p.stdout[:200]}")
    report = json.loads(p.stdout)
    if violation:
        demand(report["passed"] == (p.returncode == 0), "Inconsistent verdict")
    return report


def policy(p, target, policies=policies):
    for src in (policies / p).iterdir():
        dest = target / src.name
        demand(
            not dest.is_symlink() and dest.resolve().parent == target,
            "Unsafe config path",
        )
        shutil.copyfile(src, dest)


def check_project(path):
    return command(
        ["easement", "check", "--no-cache", "--no-baseline", "--format", "json"],
        path,
        True,
    )


def deployment(root, target, gen=gen):
    model = read(gen / "deployment.json")
    services, files = model["services"], model["files"]
    compose = model["source"]
    actual = yaml.safe_load((root / compose).read_text())["services"]
    demand(
        actual.keys() == services.keys(),
        "Compose service list differs from model: " + str(set(actual) ^ set(services)),
    )
    edges = defaultdict(list)
    for service, spec in actual.items():
        group = services[service]
        for other in spec.get("depends_on", {}):
            dest = services[other]
            if group != dest:
                edges[group, dest].append(
                    {"file": compose, "service": service, "depends_on": other}
                )
        env = spec.get("environment", {})
        if isinstance(env, list):
            env = dict(x.split("=", 1) for x in env if "=" in x)
        for key, value in env.items():
            if not isinstance(value, str) or "://" not in value:
                continue
            host = urlsplit(value).hostname
            if host in services and services[host] != group:
                edges[group, services[host]].append(
                    {
                        "file": compose,
                        "service": service,
                        "environment": key,
                        "host": host,
                    }
                )
    (rule,) = model["browser"].values()
    src = root / rule["path"]
    scan = command(["node", str(home / "browser.cjs"), str(src)], root)
    unknown = []
    for call in scan["calls"]:
        call["file"] = str(Path(rule["path"]) / call["file"])
        if call["dynamic"]:
            unknown.append(call)
            continue
        dest = (
            rule["to"]
            if call["host"] in rule["hosts"]
            else services.get(call["hostname"])
        )
        if dest and dest != rule["from"]:
            edges[rule["from"], dest].append(call)
    # A single import per distinct edge. Never interpolate source text or URLs as code.
    target.mkdir()
    policy("_deployment", target, gen / "easement")
    lines = {group: ["marker = 1"] for group in files}
    evidence = {}
    for i, ((a, b), items) in enumerate(sorted(edges.items())):
        lines[a].append(f"from {Path(files[b]).stem} import marker as edge_{i}")
        evidence[files[a], len(lines[a])] = items
    for g, f in files.items():
        (target / f).write_text("\n".join(lines[g]) + "\n")
    report = check_project(target)
    demand(
        report["stats"]["files"] == len(files)
        and report["stats"]["internal_deps"] >= len(edges)
        and not report["evidence_gaps"],
        "Incomplete service graph index",
    )
    for v in report["violations"]:
        v["sources"] = evidence.get((v["file"], v["line"]), [])
    report.update(
        browser_files=scan["scanned"],
        dynamic_calls=unknown,
        edges=[
            {"from": a, "to": b, "sources": v} for (a, b), v in sorted(edges.items())
        ],
    )
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True, type=Path)
    cli.add_argument("project", type=Path)
    args = cli.parse_args()
    try:
        subprocess.run(
            [
                sys.executable,
                str(home / "generate.py"),
                "--model",
                str(args.model),
                "--check",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        with tempfile.TemporaryDirectory() as tmp:
            report = deployment(
                args.project.resolve(),
                Path(tmp).resolve() / "graph",
                args.model.resolve().parent / "generated",
            )
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
        yaml.YAMLError,
    ) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["passed"] else 1)
