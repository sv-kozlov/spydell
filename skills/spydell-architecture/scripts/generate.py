"""Compile one extended .arch source into native Arch, Easement and LikeC4. Python 3.10+."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath

home = Path(__file__).resolve().parent
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument(
    "--check", action="store_true", help="Check generated sources without writing"
)
cli.add_argument(
    "--model", type=Path, help="Source file. Outputs go to generated/ beside it."
)
cli.add_argument(
    "--context",
    metavar="FILE_OR_MODULE",
    help="Show matching scope and one-hop dependencies, without writing",
)
cli.add_argument(
    "--map",
    action="store_true",
    help="List modules, files and dependencies without writing",
)
args = cli.parse_args()
if args.model:
    model = args.model.resolve()
    home = model.parent
else:
    models = list(home.glob("*.arch"))
    if len(models) != 1:
        cli.error("Pass --model path/to/model.arch")
    model = models[0]
if sum((args.check, args.map, bool(args.context))) > 1:
    cli.error("Choose one mode")


def require(value, message):
    if not value:
        raise SystemExit(message)


def as_json(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def safe(path):
    p = PurePosixPath(path)
    require(
        path and not p.is_absolute() and ".." not in p.parts and "\\" not in path,
        f"Invalid path {path}",
    )
    return p


def ident(s):
    require(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", s), f"Invalid identifier {s}")
    return s


def seq(s):
    if s is None:
        return []
    items = [x.strip() for x in s.split(";")]
    require(
        all(items) and len(items) == len(set(items)), f"Empty or duplicate value in {s}"
    )
    return items


# Strict scopes prevent an ignored typo from quietly weakening a rule.
fields = {
    "root": "ARCH EXT SYS DESC VIEWS",
    "PACKAGES": "NAMES",
    "PROJECT": "ROOT EXCLUDE NO_CYCLES",
    "GROUP": "INCLUDE ALLOW FORBID_SYMBOL",
    "CONT": "PROJECT_REF PATH LABEL KIND DESC DIRECTORY SERVICES",
    "MOD": "LABEL FILE FILES BND OWN CHECK DEP CALL",
    "RULE": "TYPE FROM TO WHY MODULE CONSTRAINT BROWSER_HOSTS DEFER HOLD REQUEST ON_BUSY",
}
children = {"root": "PACKAGES PROJECT CONT RULE", "CONT": "MOD", "PROJECT": "GROUP"}


def parse(source):
    tree = {}
    chain = [("root", tree)]
    for line_no, line in enumerate(source.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        pos = f"Line {line_no}: {line.strip()}"
        match = re.fullmatch(r"( *)([A-Z_]+): +(.+)", line.rstrip())
        require(match, pos)
        space, key, value = match.groups()
        depth = len(space) // 2
        require(not len(space) % 2 and depth < len(chain), pos)
        chain = chain[: depth + 1]
        scope, obj = chain[-1]
        if key in children.get(scope, "").split():
            block = obj.setdefault(key, {})
            require(ident(value) not in block, "Duplicate " + pos)
            block[value] = {}
            chain.append((key, block[value]))
        else:
            require(
                key in fields[scope].split() and key not in obj,
                "Unknown or duplicate field. " + pos,
            )
            obj[key] = value
    return tree


def needed(obj, keys, where):
    missing = set(keys.split()) - obj.keys()
    require(not missing, f"{where}: missing {sorted(missing)}")


doc = parse(model.read_text(encoding="utf-8"))
needed(doc, "ARCH EXT SYS DESC PROJECT CONT", "root")
require((doc["ARCH"], doc["EXT"]) == ("0.4", "2"), "Expected ARCH 0.4 and EXT 2")
system = ident(doc["SYS"])
slug = system.lower()
views = seq(doc.get("VIEWS"))
require(set(views) <= doc["CONT"].keys(), "Unknown view scope")
projects = {}
roots = {}
for name, block in doc["PROJECT"].items():
    needed(block, "ROOT", name)
    root = str(safe(block["ROOT"]))
    require(
        root not in projects and root != ".", "Duplicate or empty project root " + root
    )
    roots[name] = root
    spec = {
        "map": {},
        "exclude": seq(block.get("EXCLUDE")),
        "extra": {},
        "allow": {},
        "symbols": {},
    }
    if "NO_CYCLES" in block:
        require(block["NO_CYCLES"] in ("true", "false"), "Invalid NO_CYCLES")
        spec["no_cycles"] = block["NO_CYCLES"] == "true"
    for g, opts in block.get("GROUP", {}).items():
        require(opts, "Empty group " + g)
        for k, t in [
            ("INCLUDE", "extra"),
            ("ALLOW", "allow"),
            ("FORBID_SYMBOL", "symbols"),
        ]:
            if k in opts:
                spec[t][g] = seq(opts[k])
    projects[root] = spec

services, manifests, browsers = {}, {}, {}
areas, mods, titles, labels = {}, {}, {}, {}
imports = set()
runtime = set()
for k, c in doc["CONT"].items():
    needed(c, "PROJECT_REF PATH LABEL KIND DESC MOD", k)
    for svc in seq(c.get("SERVICES")):
        require(ident(svc) not in services, "Duplicate service " + svc)
        services[svc] = k
    pr = c["PROJECT_REF"]
    require(pr == "-" or pr in roots, "Unknown project " + pr)
    project = roots.get(pr)
    path = str(safe(project or ".") / safe(c["PATH"]))
    titles[k] = c["LABEL"], c["KIND"]
    areas[k] = {"path": path, "description": c["DESC"], "modules": []}
    if "DIRECTORY" in c:
        require(project, "Directory needs a project")
        projects[project]["map"][k] = ident(c["DIRECTORY"])
    for mid, m in c["MOD"].items():
        ref = k + "/" + mid
        needed(m, "LABEL FILE BND", ref)
        require(
            ("DIRECTORY" in c) != ("CHECK" in m), "Choose DIRECTORY or CHECK for " + ref
        )
        if m.get("CHECK") == "compose":
            require(
                not project and k in services.values() and not m.get("FILES"),
                "Invalid Compose source",
            )
            manifests[ref] = str(safe(path) / safe(m["FILE"]))
        elif "CHECK" in m:
            require(project, "Missing project for " + ref)
            projects[project]["map"][ref] = ident(m["CHECK"])
        labels[ref] = m["LABEL"]
        local = seq(m.get("DEP"))
        calls = seq(m.get("CALL"))
        require(not set(local) & set(calls), "Duplicate edge " + ref)
        imports.update((ref, x) for x in local)
        runtime.update((ref, x) for x in calls)
        file = str(safe(m["FILE"]))
        require(file != ".", "Empty FILE " + ref)
        mods[ref] = {
            "id": ref,
            "file": file,
            "files": [str(safe(x)) for x in seq(m.get("FILES"))],
            "boundary": m["BND"],
            "owns": m.get("OWN", mid),
            "depends_on": local + calls,
        }
        areas[k]["modules"].append(mods[ref])
edges = sorted(imports | runtime)
for a, b in edges:
    require(b in mods and a != b, f"Invalid edge {a} -> {b}")
    if (a, b) in imports:
        require(
            doc["CONT"][a.split("/")[0]]["PROJECT_REF"]
            == doc["CONT"][b.split("/")[0]]["PROJECT_REF"],
            "Inter-project links must be explicit CALL edges: " + a + " -> " + b,
        )


def members(name):
    if name in mods:
        return [name]
    require(name in areas, "Unknown scope " + name)
    return [m["id"] for m in areas[name]["modules"]]


packages = {}
for name, s in doc.get("PACKAGES", {}).items():
    needed(s, "NAMES", name)
    packages["@" + name] = seq(s["NAMES"])
rules, deferred = {}, {}
probes = {}
for name, block in doc.get("RULE", {}).items():
    r = dict(block)
    if "BROWSER_HOSTS" in r:
        needed(r, "TYPE FROM TO", name)
        a, b = r["FROM"], r["TO"]
        require(
            r["TYPE"] == "no_dependency"
            and "DEFER" not in r
            and a != b
            and {a, b} <= set(services.values())
            and doc["CONT"][a]["PROJECT_REF"] in roots,
            "Bad browser rule " + name,
        )
        hosts = seq(r.pop("BROWSER_HOSTS"))
        require(
            all(re.fullmatch(r"(?:[a-zA-Z0-9.-]+|\[::1\]):[0-9]+", h) for h in hosts),
            "Bad host",
        )
        browsers[name] = {"from": a, "to": b, "path": areas[a]["path"], "hosts": hosts}
    if "DEFER" in r:
        require(
            r.get("TYPE") in ("no_dependency", "boundary"), "Invalid DEFER: " + name
        )
        deferred[name] = r.pop("DEFER")
    if r.get("TYPE") == "single_slot":
        require(
            set(r) == {"TYPE", "MODULE", "HOLD", "REQUEST", "ON_BUSY"}
            and r["MODULE"] in mods
            and name not in deferred
            and not probes,
            "Expected one single_slot rule: " + name,
        )
        hold, request = r["HOLD"], r["REQUEST"]
        require(
            hold != request
            and all(re.fullmatch(r"/[A-Za-z0-9_/-]+", u) for u in (hold, request)),
            "Invalid HTTP routes",
        )
        require(
            re.fullmatch(r"[45][0-9]{2} [A-Za-z0-9_-]+", r["ON_BUSY"]),
            "Invalid ON_BUSY",
        )
        status, code = r["ON_BUSY"].split()
        probes[name] = {
            "module": r["MODULE"],
            "file": str(
                safe(areas[r["MODULE"].split("/")[0]]["path"])
                / mods[r["MODULE"]]["file"]
            ),
            "hold": hold,
            "request": request,
            "status": int(status),
            "error": code,
        }
        description = f"Общий слот на экземпляр для POST {hold} и POST {request}. Если занят, {status} {code} до загрузки файла."
        mods[r["MODULE"]]["boundary"] += " " + description
        r = {"TYPE": "boundary", "MODULE": r["MODULE"], "CONSTRAINT": description}
        deferred[name] = "Вне Easement. Требуется отдельный тест HTTP."
    if r.get("TYPE") == "boundary":
        require(
            set(r) == {"TYPE", "MODULE", "CONSTRAINT"}
            and r["MODULE"] in mods
            and name in deferred,
            "Boundary must name a module, constraint and DEFER: " + name,
        )
    else:
        require(
            set(r) == {"TYPE", "FROM", "TO", "WHY"}
            and r["TYPE"] in ("no_dependency", "no_import_from"),
            "Invalid rule " + name,
        )
        source = members(r["FROM"])
        if r["TYPE"] == "no_import_from":
            values = []
            for item in seq(r["TO"]):
                if item.startswith("@"):
                    require(item in packages, "Unknown package set " + item)
                values.extend(packages.get(item, [item]))
            r["TO"] = "; ".join(values)
            seq(r["TO"])
        else:
            targets = {m for target in seq(r["TO"]) for m in members(target)}
            require(
                not any(a in source and b in targets for a, b in edges),
                "Conflict " + name,
            )
    rules[name] = r

# Native Arch is an output. It does not need to understand our extension.
native = ["ARCH: 0.4", "SYS: " + system, "DESC: " + doc["DESC"], ""] + [
    "CONT: " + c for c in areas
]
out = {"http-checks.json": as_json(probes)}
for name, r in rules.items():
    native += ["", "RULE: " + name]
    if r["TYPE"] == "no_import_from":
        # Arch 0.6.3 drops the pattern in no_import_from. Delegate to Easement.
        native += [
            "  TYPE: boundary",
            "  MODULE: " + r["FROM"],
            "  CONSTRAINT: Easement · " + r["WHY"] + " (" + r["TO"] + ")",
        ]
    else:
        native += [f"  {k}: {v}" for k, v in r.items()]
out["architecture/arch/system.arch"] = "\n".join(native) + "\n"
for k, c in areas.items():
    group_deps = sorted(
        {
            b.split("/")[0]
            for a, b in edges
            if a.startswith(k + "/") and not b.startswith(k + "/")
        }
    )
    txt = ["ARCH: 0.4", "CONT: " + k, "PATH: " + c["path"], "DESC: " + c["description"]]
    if group_deps:
        txt.append("DEP: " + "; ".join(group_deps))
    for m in c["modules"]:
        txt += [
            "",
            "MOD: " + m["id"].split("/")[1],
            ("  FILES: " + "; ".join([m["file"], *m["files"]]))
            if m["files"]
            else "  FILE: " + m["file"],
            "  OWN: " + m["owns"],
            "  BND: " + m["boundary"],
        ]
        if m["depends_on"]:
            txt += ["  DEP: " + "; ".join(m["depends_on"])]
    out["architecture/arch/containers/" + k + ".arch"] = "\n".join(txt) + "\n"

# Policy scopes and additional file globs only. Dependencies are derived from the model.
owners, config, skipped, translated = {}, {}, {}, {}
for project, spec in projects.items():
    paths = defaultdict(list)
    for name, component in spec["map"].items():
        files = []
        for m in members(name):
            require(m not in owners, "Overlapping scopes: " + m)
            owners[m] = (project, component)
            base = safe(areas[m.split("/")[0]]["path"]).relative_to(safe(project))
            for f in [mods[m]["file"], *mods[m]["files"]]:
                if f:
                    files.append(str(base / safe(f)))
        require(files, "No files: " + name)
        if name in areas:
            # Merge the directory of a known anchor (src/components, internal/server, ...).
            dirs = {str(PurePosixPath(f).parent) for f in files}
            require(
                len(dirs) == 1 and "." not in dirs, "Ambiguous directory scope " + name
            )
            files = [dirs.pop() + "/**"]
        paths[component].extend(files)
    for name, files in spec.get("extra", {}).items():
        paths[name].extend(str(safe(f)) for f in files)
    require(
        paths
        and set(spec["allow"]) <= set(paths)
        and set(spec["symbols"]) <= set(paths),
        "Unknown group in " + project,
    )
    assigned = [f for values in paths.values() for f in values]
    require(len(assigned) == len(set(assigned)), "Duplicate checked path in " + project)
    for f in spec["exclude"]:
        safe(f)
    require(
        not set(spec["exclude"]).intersection(
            f for files in paths.values() for f in files
        ),
        "Excluded checked file in " + project,
    )
    configs = {
        n: {
            "may_depend_on": list(spec.get("allow", {}).get(n, [])),
            "because": "Разрешены только указанные зависимости компонента " + n + ".",
        }
        for n in paths
    }
    for n, symbols in spec.get("symbols", {}).items():
        configs[n]["forbid_symbol"] = symbols
    config[project] = {
        "version": 1,
        "components": {k: {"in": sorted(set(v))} for k, v in paths.items()},
        "rules": configs,
        "exclude": spec.get("exclude", []),
    }
    if "no_cycles" in spec:
        config[project]["no_cycles"] = spec["no_cycles"]
for m, d in sorted(imports):
    if m not in owners or d not in owners:
        continue
    (p, x), (q, y) = owners[m], owners[d]
    if p == q and x != y:
        config[p]["rules"][x]["may_depend_on"].append(y)


def scopes(name):
    result = {owners[m] for m in members(name) if m in owners}
    require(result, "Unmapped scope " + name)
    return sorted(result)


# Service dependencies are actual observed edges, projected for the Python indexer.
require(
    len(manifests) <= 1 and len(browsers) <= 1 and bool(manifests) == bool(browsers),
    "Pair one Compose source with one browser rule",
)
if manifests:
    anchor, manifest = next(iter(manifests.items()))
    deployment = "_deployment"
    require(deployment not in projects, "Reserved deployment path")
    require(
        anchor.split("/")[0] in services.values()
        and manifest.endswith((".yaml", ".yml")),
        "Bad Compose manifest",
    )
    owners[anchor] = (deployment, anchor.split("/")[0])

    groups = sorted(set(services.values()))
    deployment_rules = {}
    files = {g: f"service_{i}.py" for i, g in enumerate(groups)}
    for g in groups:
        targets = sorted(
            {
                b.split("/")[0]
                for a, b in runtime
                if a.split("/")[0] == g
                and b.split("/")[0] in groups
                and b.split("/")[0] != g
            }
        )
        deployment_rules[g] = {
            "may_depend_on": targets,
            "because": "Связи сервисов должны соответствовать CALL в модели.",
        }
    config[deployment] = {
        "version": 1,
        "components": {k: {"in": [v]} for k, v in files.items()},
        "rules": deployment_rules,
    }
    out["deployment.json"] = as_json(
        {"source": manifest, "services": services, "files": files, "browser": browsers}
    )
elif services:
    raise SystemExit("SERVICES requires a Compose source")
require(owners.keys() == mods.keys(), "Unmapped modules")
for name, r in rules.items():
    if name in browsers:
        a, b = r["FROM"], r["TO"]
        deployment_rules[a]["must_not_depend_on"] = [{"name": b, "because": r["WHY"]}]
        translated[name] = [[deployment, a, "must_not_depend_on", b]]
        continue
    if name in deferred:
        skipped[name] = {"rule": r, "reason": deferred[name]}
        continue
    require(
        r["TYPE"] in ("no_dependency", "no_import_from"), "Unsupported rule " + name
    )
    translated[name] = []
    for p, x in scopes(r["FROM"]):
        for t in (s.strip() for s in r["TO"].split(";")):
            obj = config[p]["rules"][x]
            if r["TYPE"] == "no_dependency":
                dest = scopes(t)
                require(
                    all(q == p and y != x for q, y in dest),
                    "Cannot enforce across scopes: " + name,
                )
                key, values = "must_not_depend_on", [y for q, y in dest]
            else:
                require(
                    re.fullmatch(r"[A-Za-z0-9_./-]+", t),
                    "Only exact external module names supported",
                )
                key, values = "forbid_external", [t]
            for val in values:
                require(
                    key != "must_not_depend_on" or val not in obj["may_depend_on"],
                    "Conflict " + name,
                )
                obj.setdefault(key, []).append({"name": val, "because": r["WHY"]})
                translated[name].append([p, x, key, val])
require(set(skipped) == set(deferred), "Obsolete deferred rule")
for p, cfg in config.items():
    for obj in cfg["rules"].values():
        obj["may_depend_on"] = sorted(set(obj["may_depend_on"]))
        require(
            set(obj["may_depend_on"]) <= set(cfg["rules"]), "Unmapped allowance in " + p
        )
    out["easement/" + p + "/easement.yml"] = as_json(cfg)
    pyfiles = sorted(
        {f for v in cfg["components"].values() for f in v["in"] if f.endswith(".py")}
    )
    if pyfiles and all(
        not any(x in pattern for x in "*?[{")
        for group in cfg["components"].values()
        for pattern in group["in"]
    ):
        out["easement/" + p + "/pyrightconfig.json"] = as_json(
            {"include": pyfiles, "useLibraryCodeForTypes": False}
        )
out["coverage.json"] = as_json(
    {
        "modules": len(mods),
        "relations": len(edges),
        "mapped": owners,
        "projected": manifests,
        "native_modules": len(owners) - len(manifests),
        "anchors": {
            m: str(safe(areas[m.split("/")[0]]["path"]) / d["file"])
            for m, d in mods.items()
        },
        "outside_easement": sorted(set(mods) - owners.keys()),
        "translated": translated,
        "deferred": skipped,
        "partial_rules": {
            n: [m for m in members(r["FROM"]) if m not in owners]
            for n, r in rules.items()
            if n in translated and any(m not in owners for m in members(r["FROM"]))
        },
    }
)


def quote(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ") + "'"


def ref(m):
    return slug + "." + m.replace("/", ".")


out["likec4/likec4.config.json"] = as_json(
    {"name": slug + "-arch", "title": system + " · Arch"}
)
lines = [
    "// Generated from Arch.",
    "specification {",
    "  color navy #244b70",
    "  color teal #09776d",
    "  color plum #614699",
    "  element system { style { color navy } }",
    "  element app { style { color navy } }",
    "  element service { style { color teal } }",
    "  element method { style { color plum } }",
    "  element store { style { color navy; shape storage } }",
    "}",
    "model {",
    "  " + slug + " = system " + quote(system) + " " + quote(doc["DESC"]) + " {",
]
for k, c in areas.items():
    label, kind = titles[k]
    require(kind in ("app", "store", "service", "method"), "Unsupported style " + kind)
    lines += [
        f"    {k} = {kind} {quote(label)} {quote(c['description'])} {{",
        "      metadata { path " + quote(c["path"]) + " }",
    ]
    for m in c["modules"]:
        mid = m["id"].split("/")[1]
        label = labels[m["id"]]
        lines += [
            f"      {mid} = {kind} {quote(label)} {quote(m['boundary'] or mid)} {{",
            "        metadata { path " + quote(c["path"] + "/" + m["file"]) + " }",
            "      }",
        ]
    lines += ["    }"]
lines += (
    ["  }"] + ["  " + ref(m) + " -> " + ref(d) for m, d in edges] + ["}", "views {"]
)


def view(key, scope, title, items, layout):
    desc = doc["DESC"] if key == "index" else areas[scope.split(".")[-1]]["description"]
    lines.extend(
        [
            f"  view {key} of {scope} {{",
            "    title " + quote(title),
            "    description " + quote(desc),
            "    include " + ", ".join(items),
            "    autoLayout " + layout,
            "  }",
        ]
    )


view(
    "index",
    slug,
    "01 · " + system + " · Архитектурные области",
    [slug + ".*"],
    "TopBottom",
)
for i, c in enumerate(views, 2):
    nearby = sorted(
        {
            b.split("/")[0]
            for m, d in edges
            for a, b in [(m, d), (d, m)]
            if a.startswith(c + "/") and not b.startswith(c + "/")
        }
    )
    view(
        "detail_" + c,
        ref(c),
        f"{i:02} · " + titles[c][0],
        [ref(c) + ".*"] + [ref(b) for b in nearby],
        "TopBottom",
    )
lines += ["}"]
out["likec4/" + slug + ".c4"] = "\n".join(lines) + "\n"
if args.context or args.map:
    files_by_mod = {
        m: [
            str(safe(areas[m.split("/")[0]]["path"]) / f)
            for f in [data["file"], *data["files"]]
        ]
        for m, data in mods.items()
    }
    if args.map:
        print(system, doc["DESC"])
        for m, data in mods.items():
            print(m, files_by_mod[m][0], "→", ", ".join(data["depends_on"]) or "—")
    else:
        key = args.context.removeprefix("./")
        matched = [m for m, paths in files_by_mod.items() if m == key or key in paths]
        require(len(matched) == 1, "Unknown or ambiguous module. See --map")
        m = matched[0]
        obj = {
            "module": m,
            "files": files_by_mod[m],
            "boundary": mods[m]["boundary"],
            "component": owners[m],
            "imports": sorted(b for a, b in imports if a == m),
            "calls": sorted(b for a, b in runtime if a == m),
            "used_by": sorted(a for a, b in edges if b == m),
            "rules": {},
        }
        for name, r in rules.items():
            scopes_ = [r["MODULE"]] if "MODULE" in r else [r["FROM"]]
            if r["TYPE"] == "no_dependency":
                scopes_ += seq(r["TO"])
            if any(m in members(x) for x in scopes_):
                obj["rules"][name] = r
        print(as_json(obj), end="")
    raise SystemExit(0)

target = home / "generated"
stale = {str(f.relative_to(target)) for f in target.rglob("*") if f.is_file()} - set(
    out
)
require(not stale, "Unexpected generated files: " + str(stale))
for key, body in out.items():
    f = target / key
    require(
        f.resolve().is_relative_to(target.resolve()) and not target.is_symlink(),
        "Unsafe output " + key,
    )
    require(not f.is_symlink() and f.resolve() == f, "Refusing symlink " + key)
    if args.check:
        require(
            f.exists() and f.read_text(encoding="utf-8") == body, "Out of date: " + key
        )
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body, encoding="utf-8")
print(
    f"{len(areas)} areas, {len(mods)} modules, {len(edges)} edges, {len(config)} configurations."
)
print("Outside Easement:", ", ".join(skipped))
