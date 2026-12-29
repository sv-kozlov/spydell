"""Entry points. Only the host process selects root and store."""

import argparse
import json
import sys
from pathlib import Path

from .api import SCHEMAS, WORKFLOW, question_plan
from .core import Reader
from .formats import encode
from .state import Project


def _read_json_input(path):
    """Read a local, unlinked JSON input of at most 1 MB."""
    from .formats import decode_json
    from .observations import _read

    return decode_json(_read(path.absolute()).decode())


def format_pi(view, *, root=None, files=None, role=None, session=None, recipient=None):
    from .handoff import prepare

    return prepare(view, root, files, role, legacy=True, session=session, recipient=recipient)["prompt"]


def format_init(result):
    goals = {"missing": "missing", "declared": "found", "conflict": "conflicting sources"}
    storage = result['storage']
    lines = [f"Project: {result['project_name']}",
             f"Project map: {result['product_map']}",
             f"Maps: {', '.join(result['maps'])}",
             f"Created documents: {', '.join(result['created']) or 'none'}",
             f".gitignore: {storage['gitignore']}",
             f"Track in Git: {', '.join(storage['shared'])}, excluding local files.",
             f"Local only: {', '.join(storage['local'])}.",
             f"Local by default: {', '.join(storage['generated'])}.",
             f"Goal: {goals[result['goal']['status']]}. Confirmation not checked.",
             f"Next: {result['next']}"]
    lines.extend('Needs attention: ' + issue for issue in result['issues'])
    info = result.get("delegation", {})
    for purpose, title in (("review", "Ревью"), ("tasks", "Исполнение")):
        if purpose in info:
            state = info[purpose]
            lines.append(title + " — " + (state["question"] or (
                "без внешнего агента" if state["status"] == "unavailable" else
                "текущая модель" if state["status"] == "current" else
                " · ".join(filter(None, state["selected"].values())))))
    return '\n'.join(lines)


async def serve(reader):
    from .mcp_adapter import serve as serve_mcp

    await serve_mcp(reader)


def parser():
    cli = argparse.ArgumentParser(
        prog="spydell", description="Set up and manage a project with Spydell"
    )
    cli.add_argument("--root", type=Path, default=Path.cwd(), help="Source code root")
    cli.add_argument(
        "--planning-root",
        type=Path,
        help="OpenSpec project root if stored separately",
    )
    cli.add_argument("--store", help="OpenSpec store to use")
    commands = cli.add_subparsers(dest="command", required=True)
    from .experience.cli import configure as configure_experience
    from .review import configure
    from . import history_cli
    history_cli.configure(commands)

    for operation in ("diff", "knowledge"):
        cmd = commands.add_parser(operation, help="Compare Git planning documents" if operation == "diff"
                                  else "Derive a project report from planning documents")
        cmd.add_argument("--change", required=operation == "knowledge")
        cmd.add_argument("--markdown", action="store_true")
        if operation == "diff":
            cmd.add_argument("--base", default="HEAD", help="Compare from the common ancestor with HEAD")
    dashboard = commands.add_parser("dashboard", help="Open the live project dashboard in a browser")
    dashboard.add_argument("--port", type=int, default=0, help="Local port (default: an available port)")
    dashboard.add_argument("--no-open", action="store_true", help="Start the server and print its URL without opening a browser")
    dashboard.add_argument("--usage", help="JSONL usage log relative to --planning-root")
    dashboard.add_argument("--editor", choices=("auto", "vscode", "cursor", "none"), default="auto",
                           help="Open document links in this editor")

    snapshot = dashboard.add_argument_group("Initiative snapshot")
    snapshot.add_argument("--snapshot", type=Path, metavar="DIR", help="Export HTML and JSON from the initiative map")
    snapshot.add_argument("--repo", type=Path, action="append", help="OpenSpec root (repeat for multiple repositories)")
    snapshot.add_argument("--out", type=Path, help="HTML output path")
    snapshot.add_argument("--json", dest="json_path", type=Path, help="JSON output path")
    snapshot.add_argument("--no-openspec", action="store_true", help="Build the snapshot from files only")

    testing = commands.add_parser("test", help="Plan, run and review project tests")
    from .api import TEST_OPERATIONS, RUN_FIELDS
    requests = testing.add_subparsers(dest="operation", required=True)
    launch = requests.add_parser("run", help="Run an authorized suite in a test environment")
    launch.set_defaults(tool="test_run")
    for key in RUN_FIELDS:
        launch.add_argument("--"+key.replace("_","-"),required=True)
    test_help = {
        "plan": "List required checks without running them",
        "inventory": "Find test coverage and gaps for changed files",
        "render": "Generate QA checklists or agent assignments",
        "status": "Check a build or look up a run request",
        "report": "Summarize results and outstanding checks",
        "retest": "Plan a repeat check for a defect on a new build",
        "sync": "Preview or apply test plan updates",
        "publish": "Preview or write an acceptance record",
        "record": "Record observations from a test attempt",
        "import": "Import test results from a file",
        "reconcile": "Resolve an unfinished run and record cleanup",
    }
    for tool, operations in TEST_OPERATIONS.items():
        for op, (required, optional) in operations.items():
            if tool=="test_record" and op in ("sync","publish"):
                continue
            request = requests.add_parser(op, help=test_help[op])
            if op in ("sync","publish"):
                request.add_argument("--write", action="store_true", help="Apply the previewed changes")
                if op=="publish":
                    request.add_argument("--expected",default=argparse.SUPPRESS)
            request.set_defaults(tool=tool)
            for key in ["change", *required.split(), *optional.split()]:
                field = SCHEMAS[tool]["properties"][key]
                options = {"default": argparse.SUPPRESS, "required": key=="change" or key in required.split()}
                if field["type"]=="boolean":
                    options["action"]="store_true"
                if field["type"]=="integer":
                    options["type"]=int
                flags=["--"+key.replace("_","-")]
                if key=="case":
                    flags.append("--check")
                request.add_argument(*flags,**options)
    configure(commands)
    configure_experience(commands)
    migration = commands.add_parser("migrate", help="Preview English labels in active plans and maps")
    scope = migration.add_mutually_exclusive_group()
    scope.add_argument("--change", help="Only the tracked task files of this active OpenSpec change")
    scope.add_argument("--initiative", help="Only the map and roadmap in this docs/.spydell subdirectory")
    migration.add_argument("--apply", action="store_true", help="Write the changes in one recoverable transaction")
    migration.add_argument("--json", action="store_true", help="Return a machine-readable report")
    doctor = commands.add_parser("doctor", help="Check the installation and project without making changes")
    doctor.add_argument("--change", help="OpenSpec change to check")
    doctor.add_argument("--bundle", action="store_true", help="Check shared bundle history and limits")
    doctor.add_argument("--observations", type=Path, help="File containing observed client and server information")
    doctor.add_argument(
        "--document", type=Path, action="append", default=[], dest="documents", help="Document to check (repeatable)"
    )
    doctor.add_argument(
        "--skills-dir", type=Path, action="append", default=[], dest="skills", help="Additional skills directory (repeatable)"
    )
    for name in ("codex", "claude"):
        doctor.add_argument(f"--{name}-config", type=Path, dest=name, help=f"Path to the {name} configuration file")

    docs = commands.add_parser("validate", help="Validate a map, roadmap or traceability matrix")
    docs.add_argument("kind", choices=("map", "roadmap", "trace"))
    docs.add_argument("path", type=Path)
    docs.add_argument("--map", type=Path)

    delegate = commands.add_parser("delegate", help="Check saved agent responses without calling a model")
    mode = delegate.add_mutually_exclusive_group(required=True)
    mode.add_argument("--contract", type=Path, help="Lead agent contract as a JSON file")
    mode.add_argument("--summary", action="store_true", help="Summarize accepted tasks and usage")
    delegate.add_argument("--run-tests", action="store_true",
                          help="Run trusted Python code and tests in a copy without OS isolation")
    access = commands.add_parser("mcp-access", help="Manage local MCP operation permissions")
    actions = access.add_subparsers(dest="action", required=True)
    actions.add_parser("show", help="Show effective permissions")
    actions.add_parser("mode", help="Switch access mode").add_argument("target", choices=("read_only", "custom", "full"))
    for action in ("allow", "deny", "remove"):
        actions.add_parser(action).add_argument("target", metavar="RULE")
    commands.add_parser("mcp", help="Start the local MCP server over stdio")
    commands.add_parser("facts", help="Report on a test snapshot and conditions from stdin without a model")
    codex = commands.add_parser("codex", help="Send JSONL assignments to a separate Codex session")
    codex.add_argument("--model", help="Codex model")
    codex.add_argument("--workspace-write", dest="writable", action="store_true",
                       help="Allow writes to the workspace for the assigned implementation")
    init = commands.add_parser("init", help="Create missing project maps and update .gitignore")
    for purpose in ("review", "tasks"):
        init.add_argument("--" + purpose + "-agent", dest=purpose, nargs="+", metavar="NAME",
                          help="current, off or client [provider [model]]")
    init.add_argument("--inspect", action="store_true", help="List local agents, models and permissions without writing")
    init.add_argument("--check-provider", choices=("openrouter", "opencode-go"),
                      help="With --inspect, check the selected account and list models over HTTPS")
    init.add_argument("--json", action="store_true", dest="init_json", help="Print the result as JSON")
    commands.add_parser("ids-export", help="Export the inventory of assigned IDs")
    bundle = commands.add_parser("bundle-create", help="Write linked resources and a traceability matrix")
    bundle.add_argument("--request", type=Path, required=True, help="JSON file containing change, resources and matrix")
    commands.add_parser("transaction-recover", help="Recover an interrupted bundle write")
    for mode in ('move-preview', 'move-apply'):
        move = commands.add_parser(mode, help="Preview or apply a record move")
        move.add_argument('--request', type=Path, required=True)
        if mode == 'move-apply':
            move.add_argument('--version', required=True)
    ids_compare = commands.add_parser("ids-compare", help="Compare two ID inventories")
    ids_compare.add_argument("--left", type=Path, required=True)
    ids_compare.add_argument("--right", type=Path, required=True)
    for name in WORKFLOW:
        cmd = commands.add_parser(name.replace("_", "-"), help=f"Run {name.replace('_', '.')} on a JSON request")
        cmd.add_argument("--request", type=Path, required=True)
    for name, spec in SCHEMAS.items():
        if name in WORKFLOW:
            continue
        if name.startswith("test_") or name in ("init", "ids_export", "ids_compare", "config_check", "bundle_create", "transaction_recover", "move_preview", "move_apply"):
            continue
        cmd = commands.add_parser(
            "ask" if name == "ask" else "check",
            help="Find context and sources"
            if name == "ask"
            else "Check a change or select the next project step with next",
        )
        if name == "execute":
            output = cmd.add_mutually_exclusive_group()
            output.add_argument("--answer", action="store_true",
                                help="Print question_plan block sizes as plain text")
            output.add_argument("--pi", action="store_true",
                                help="Prepare a context or handoff assignment for Pi")
            output.add_argument("--delegate", action="store_true", help="Prepare a JSON assignment for any client")
            output.add_argument("--compare-matrix", type=Path, metavar="JSON",
                                help="Compare a full matrix with an earlier check matrix export")
            from .handoff import ROLES

            cmd.add_argument("--role", choices=ROLES)
            cmd.add_argument("--agent-files", "--pi-files", dest="pi_files", metavar="JSON",
                             help="Available files and assignment as JSON, or - for stdin")
            output.add_argument(
                "--markdown",
                action="store_true",
                help="Render a next draft, matrix or report as Markdown",
            )
        for key, field in spec["properties"].items():
            options = {"default": argparse.SUPPRESS}
            if "description" in field:
                options["help"] = field["description"]
            if key == "brief":
                options.update(help=field["description"], metavar="GOAL")
            if key == "defer_evidence":
                options["help"] = "Defer evidence and mark the response as incomplete"
            if field["type"] == "boolean":
                options["action"] = "store_true"
            if field["type"] == "integer":
                options["type"] = int
            if field["type"] == "array":
                options["action"] = "append"
            if "enum" in field:
                options["choices"] = field["enum"]
            if key == "operation" or (name == "ask" and key == "question"):
                cmd.add_argument(key, **options)
            else:
                cmd.add_argument(
                    "--" + ({"paths": "path", "profiles": "profile"}.get(key, key.replace("_", "-"))),
                    dest=key,
                    required=key in spec["required"],
                    **options,
                )
    return cli


def validate_document(root, kind, path, map_path):
    from .state import within

    if (Path(__file__).parent / "doc_checks.py").is_file():
        from . import doc_checks as checks
    else:
        from skills.spydell.scripts import check as checks
    root = root.resolve(strict=True)
    path = within(root, root / path)
    if map_path and kind != "roadmap":
        raise ValueError("--map применяется только к roadmap")
    if map_path:
        map_path = within(root, root / map_path)
    if not path.exists() or (map_path and not map_path.is_file()):
        raise ValueError("Нет документа или каталога пакета")
    issues = []
    if kind == "trace":
        if not path.is_dir() or any(p.is_symlink() for p in path.rglob("*")):
            raise ValueError("Нужен каталог пакета без внешних ссылок")
        checks.check_trace(path, issues)
    elif kind == "map":
        checks.check_map(path, issues)
    else:
        checks.check_roadmap(path, map_path, issues)
    return {"valid": not issues, "issues": issues}


def main():
    args = vars(parser().parse_args())
    try:
        command = args.pop("command")
        if command == "experience":
            from .experience.cli import run

            if args["action"] == "benchmark" and args["execute"] and not args["expected"]:
                raise ValueError("Сначала выполните предпросмотр и передайте --expected MANIFEST")
            print(encode(run(**args)))
            return 0
        if command == "validate":
            report = validate_document(
                args["root"], args["kind"], args["path"], args["map"]
            )
            print(encode(report))
            return 0 if report["valid"] else 1
        if command == "review":
            if args["request"] in ("providers", "models", "doctor", "status", "configure"):
                from .review_diagnostics import diagnose

                result = diagnose(args)
                print(encode(result))
                return int("error" in result or any("error" in row for row in result.get("routes", [])))
            from .review import run

            result = run(args)
            print(encode(result))
            return int(args["request"] == "test" and result.get("generation") is not True)
        if command == "mcp-access":
            from .mcp_access_cli import run

            return run(**args)
        reader = Reader(
            Project(args.pop("root"), args.pop("planning_root"), args.pop("store"))
        )
        if command in ("history", "commit"):
            from .history_cli import execute
            result = execute(reader.project, **args)
            print("\n".join(result["lines"]) if command == "commit" else encode(result))
            return 0 if result.get("complete", True) else 1
        if command in ("diff", "knowledge"):
            from . import semantic
            if reader.project.store:
                raise ValueError("Укажите рабочую копию Git через --planning-root")
            root = reader.project.planning
            render = args.pop("markdown")
            result = semantic.compare(root, **args) if command == "diff" else semantic.report(root, **args)
            print(semantic.markdown(result) if render else encode(result))
            return 0
        handler = command.replace("-", "_")
        if handler in WORKFLOW:
            from .formats import decode_json
            from .observations import _read
            request = decode_json(_read(args["request"].absolute(), limit=32_000_000).decode())
            data = reader.call(handler, request, channel="cli")
            print(encode(data))
            return 0 if data.get("complete") else 1
        if command == "dashboard":
            output = {key: args.pop(key) for key in ("snapshot", "repo", "out", "json_path", "no_openspec")}
            if output["snapshot"]:
                from .dashboard_data import export

                if args["port"] or args["usage"] or args["editor"] != "auto" or args["no_open"] or reader.project.store:
                    raise ValueError("Для снимка укажите только параметры выгрузки")
                print(encode(export(**output)))
                return 0
            if any(output.values()):
                raise ValueError("Параметры выгрузки требуют --snapshot DIR")
            from .dashboard import run

            return run(reader.project, **args)
        if command == "test":
            tool=args.pop("tool")
            if args.pop("write",False):
                tool="test_record"
            if tool=="test_run":
                args.pop("operation")
            data = reader.call(tool,args, channel="cli")
            print(data["markdown"] if "markdown" in data and args.get("format") != "json" else encode(data))
            if tool == "test_run":
                return int(data["state"] in ("failed", "cancelled", "cleanup_failed", "outcome_unknown"))
            if args["operation"] in ("import", "record"):
                return int(data["result"] == "conflict")
            return 0
        if command == "migrate":
            from .migrate import migrate

            as_json = args.pop("json")
            report = migrate(reader.project, **args)
            if as_json:
                print(encode(report))
            else:
                if report.get("diff"):
                    print(report["diff"])
                if report["applied"]:
                    for name in report["files"]:
                        print("Updated:", name)
                print(f"Scanned {report['scanned']} files. "
                      f"{'Updated' if report['applied'] else 'Would update'} {len(report['files'])}.")
                if report["recheck"]:
                    print("Recheck plan revisions and approvals after migration:", ", ".join(report["recheck"]))
                if report["line_shifts"]:
                    print("Line numbers shift to preserve heading anchors. Check #L links to:",
                          ", ".join(report["line_shifts"]))
            return 0
        if command == "doctor":
            from .doctor import diagnostics

            print(encode(diagnostics(reader.project, **args)))
            return 0
        if command == "delegate":
            from .delegate import evaluate, summary
            from .formats import decode_json

            raw = sys.stdin.buffer.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError("Журнал больше 4 МБ")
            record = decode_json(raw.decode())
            if args["summary"]:
                if args["run_tests"]:
                    raise ValueError("Для сводки не запускают тесты")
                result = summary(record)
            else:
                contract = _read_json_input(args["contract"])
                result = evaluate(reader.project.root, contract, record, args["run_tests"])
            print(encode(result))
            return 0 if result.get("complete", result.get("accepted")) else 1
        if command == "facts":
            from .formats import decode_json
            from .observations import ObservationCheck

            result = ObservationCheck(reader.project.root, decode_json(sys.stdin.read())).facts()
            print(encode(result))
            return int(result["observation_check"]["status"] == "failed")
        if command == "codex":
            from .codex import run

            return run(reader, sys.stdin, **args)
        elif command == "mcp":
            import asyncio

            asyncio.run(serve(reader))
        elif command == "init":
            from .agents import configure, describe, discover
            from . import mcp_access

            if args["check_provider"] and not args["inspect"]:
                raise ValueError("Для проверки аккаунта укажите --inspect")
            if args["inspect"]:
                if args["review"] or args["tasks"]:
                    raise ValueError("--inspect только показывает варианты. Уберите параметры выбора")
                info = discover(reader.project.root)
                info["mcp"] = mcp_access.describe(mcp_access.load(reader.project))
                if args["check_provider"]:
                    from .review_catalog import inspect_account

                    info["account"] = inspect_account(args["check_provider"])
                print(encode({"delegation": info}) if args["init_json"] else describe(info))
                return int("account" in info and info["account"]["status"] != "ok")
            data = reader.call("init", {})
            if "delegation" in data:
                data["delegation"]["mcp"] = mcp_access.describe(mcp_access.load(reader.project))
                interactive = sys.stdin.isatty() and sys.stdout.isatty() and not args.get("init_json")
                configure(reader.project.root, data["delegation"], args, interactive)
            print(encode(data) if args.get("init_json") or not sys.stdout.isatty() or 'project_name' not in data else format_init(data))
            return 0 if data.get("complete") else 1
        elif command == "ids-export":
            data = reader.call("ids_export", {})
            print(encode(data))
            return 0 if data.get("complete") else 1
        elif command == "bundle-create":
            if args["request"].stat().st_size > 1_000_000:
                raise ValueError("Запрос набора слишком велик")
            data = reader.call("bundle_create", json.loads(args["request"].read_text(encoding="utf-8")))
            print(encode(data))
            return 0 if data.get("complete") else 1
        elif command == "transaction-recover":
            data = reader.call("transaction_recover", {})
            print(encode(data))
            return 0 if data.get("complete") else 1
        elif command in ("move-preview", "move-apply"):
            if args['request'].stat().st_size > 1_000_000:
                raise ValueError('Запрос переноса слишком велик')
            request = json.loads(args['request'].read_text(encoding='utf-8'))
            data = reader.call(command.replace('-', '_'), {'request': request, **({'version': args['version']} if command == 'move-apply' else {})})
            print(encode(data))
            return 0
        elif command == "ids-compare":
            for name in ("left", "right"):
                path = args[name]
                if path.stat().st_size > 8_000_000:
                    raise ValueError("Ведомость слишком велика")
                args[name] = json.loads(path.read_text(encoding="utf-8"))
            data = reader.call("ids_compare", args)
            print(encode(data))
            return 0 if data.get("complete") and not data.get("conflicts") else 1
        else:
            if args.get("operation") == "question_plan" and "plan" in args:
                args["plan"] = json.loads(args["plan"])
            if args.get("operation") == "questions" and "references" in args:
                args["references"] = [json.loads(value) for value in args["references"]]
            if args.get("operation") == "questions" and "questions" in args:
                args["questions"] = [json.loads(value) for value in args["questions"]]
            if args.get("operation") in ("resource", "resource_edit") and "resource" in args:
                args["resource"] = json.loads(args["resource"])
            answer = args.pop("answer", False)
            if answer and args.get("operation") != "question_plan":
                raise ValueError("--answer допустим только для question_plan")
            render = args.pop("markdown", False)
            baseline = args.pop("compare_matrix", None)
            if (baseline or render) and ("max_tokens" in args or args.get("detail") == "summary"):
                raise ValueError("Для сравнения и Markdown нужны полные строки")
            if baseline and (args.get("operation") != "matrix" or {"task", "brief", "requirement", "decision", "case"} & args.keys()):
                raise ValueError("--compare-matrix требует check matrix без фильтров")
            pi = args.pop("pi", False)
            pi_files = args.pop("pi_files", None)
            delegate = args.pop("delegate", False)
            role = args.pop("role", None)
            if (pi_files is not None or role) and not (pi or delegate):
                raise ValueError("Для списка файлов или роли нужно --delegate или --pi")
            if (pi or delegate) and (args.get("operation") not in ("context", "handoff") or "brief" in args):
                raise ValueError("Передача доступна только для context и handoff задачи")
            if render and "brief" in args:
                raise ValueError("Для краткой сверки уберите --markdown")
            if render and args.get("operation") not in ("matrix", "report", "next"):
                raise ValueError("--markdown допустим для next, matrix и report")
            data = reader.call("ask" if command == "ask" else "execute", args)
            if data.get("operation") == "matrix" and data.get("scope") == "change":
                from .identities import _lineage
                roots, path = _lineage(reader.project.planning)
                if roots and path:
                    data["git"] = dict(roots=roots, path=path)
            if baseline:
                from .artifacts import compare_matrix

                comparison = compare_matrix(_read_json_input(baseline), data)
                print(encode(comparison))
                return 0 if comparison["unchanged"] else 1
            if answer:
                print(question_plan.answer_text(data))
                return 0
            if delegate or pi:
                address = dict(session=args.get("session"), recipient=args.get("recipient"))
            if delegate:
                from .handoff import prepare

                project = reader.project
                print(encode(prepare(data, project.root, pi_files, role, planning=project.planning,
                                     store=project.store, **address)))
            elif pi:
                print(format_pi(data, root=reader.project.root, files=pi_files, role=role, **address))
            elif render:
                from .artifacts import markdown

                if "operation" not in data:
                    raise ValueError(str(data.get("issues")))
                print(markdown(data))
            else:
                print(encode(data))
    except (ValueError, OSError, ImportError) as error:
        print(encode({"error": str(error), "authorized": False}), file=sys.stderr)
        return 2
    return 0
