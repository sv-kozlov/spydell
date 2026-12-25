"""Entry points. Only the host process selects root and store."""

import argparse
import json
import sys
from pathlib import Path

from .api import SCHEMAS, question_plan
from .core import Reader
from .state import Project


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def format_pi(view, *, root=None, files=None, role=None, session=None, recipient=None):
    from .handoff import prepare

    return prepare(view, root, files, role, legacy=True, session=session, recipient=recipient)["prompt"]


def format_init(result):
    goals = {"missing": "не найдена", "declared": "найдена", "conflict": "есть расхождения"}
    storage = result['storage']
    statuses = dict(created='создан', updated='обновлён', unchanged='без изменений')
    lines = [f"Проект: {result['project_name']}",
             f"Карта проекта: {result['product_map']}",
             f"Карты: {', '.join(result['maps'])}",
             f"Создано документов: {', '.join(result['created']) or 'нет'}",
             f".gitignore — {statuses[storage['gitignore']]}",
             f"Для Git — {', '.join(storage['shared'])}, кроме локальных файлов.",
             f"Только локально — {', '.join(storage['local'])}.",
             f"По умолчанию локально — {', '.join(storage['generated'])}.",
             f"Цель: {goals[result['goal']['status']]}; подтверждение не проверено.",
             f"Дальше: {result['next']}"]
    lines.extend('Требует внимания: ' + issue for issue in result['issues'])
    info = result.get("delegation", {})
    for purpose, title in (("review", "Внешнее ревью"), ("tasks", "Внешнее исполнение")):
        if purpose in info:
            state = info[purpose]
            lines.append(title + " — " + (state["question"] or (
                "не требуется" if state["status"] == "unavailable" else state["selected"]["agent"])))
    return '\n'.join(lines)


async def serve(reader):
    import asyncio

    from mcp import types
    from mcp.server import Server
    from mcp.server.stdio import stdio_server

    from .doctor import PACKAGE, package_info
    from . import interview

    build = package_info(PACKAGE)
    server = Server("spydell", version=build["version"] + "+" + build["build"])

    @server.list_tools()
    async def tools():
        descriptions = {
            "test_run": "Запустить локально разрешённый набор на выбранном стенде.",
            "test_record": "Сохранить локальные наблюдения без запуска.",
            "test_query": "Прочитать план проверок проекта без запуска.",
            "init": "Создать недостающие карты Spydell и дополнить .gitignore локальными исключениями.",
            "ids_export": "Собрать ведомость идентификаторов, созданных утилитой, для сравнения копий проекта.",
            "config_check": "Проверить локальную конфигурацию OpenSpec и доступность указанных внешних хранилищ без загрузки.",
            "bundle_create": "Создать связанные ресурсы и строки матрицы как восстанавливаемый набор.",
            "transaction_recover": "Восстановить исходные документы после прерванной записи набора.",
            "move_preview": "Показать перенос задачи, требования или проверки и изменения прямых ссылок.",
            "move_apply": "Применить ранее просмотренный перенос после повторной сверки редакции.",
            "ids_compare": "Сравнить две ведомости и показать конфликты назначенных идентификаторов.",
            "ask": "Найти контекст и источники в проекте. paths — относительные пути, previous — версия ответа для той же session и recipient.",
            "execute": "Проверки и выборка проекта; questions, resource и resource_edit записывают подготовленные документы.",
        }
        return [
            types.Tool(
                name=k,
                description=descriptions[k],
                inputSchema=v,
                annotations=types.ToolAnnotations(
                    readOnlyHint=(k in ("test_query", "ask", "ids_export", "ids_compare", "config_check", "move_preview")), openWorldHint=k == "test_run"
                ),
            )
            for k, v in SCHEMAS.items()
        ] + [interview.tool()]

    @server.list_resources()
    async def resources():
        return [interview.resource()]

    @server.read_resource()
    async def read(uri):
        return interview.read(uri)

    @server.call_tool()
    async def call(name, arguments):
        if name == interview.NAME:
            return interview.show(arguments)
        result = await asyncio.to_thread(reader.call, name, arguments)
        content = [types.TextContent(type="text", text=encode(result))]
        if name == "execute" and arguments.get("operation") == "question_plan" and "answer" in result:
            return types.CallToolResult(content=content, structuredContent=result)
        return content

    async with stdio_server() as (input_stream, output_stream):
        await server.run(
            input_stream, output_stream, server.create_initialization_options()
        )


def parser():
    cli = argparse.ArgumentParser(
        prog="spydell", description="Инициализация и ведение проекта через Spydell"
    )
    cli.add_argument("--root", type=Path, default=Path.cwd(), help="Корень исходников")
    cli.add_argument(
        "--planning-root",
        type=Path,
        help="Корень проекта OpenSpec, если хранится отдельно",
    )
    cli.add_argument("--store", help="Явно выбранное хранилище OpenSpec")
    commands = cli.add_subparsers(dest="command", required=True)
    from .experience.cli import configure as configure_experience
    from .review import configure

    dashboard = commands.add_parser("dashboard", help="Живой дашборд проекта в браузере")
    dashboard.add_argument("--port", type=int, default=0, help="Локальный порт (по умолчанию свободный)")
    dashboard.add_argument("--no-open", action="store_true", help="Только напечатать адрес и запустить сервер")
    dashboard.add_argument("--usage", help="Журнал расхода JSONL относительно --planning-root")
    dashboard.add_argument("--editor", choices=("auto", "vscode", "cursor", "none"), default="auto",
                           help="Ссылки на документы в редакторе")

    snapshot = dashboard.add_argument_group("Снимок инициативы")
    snapshot.add_argument("--snapshot", type=Path, metavar="DIR", help="Выгрузить HTML и JSON по карте инициативы")
    snapshot.add_argument("--repo", type=Path, action="append", help="Корень с OpenSpec, можно указать несколько")
    snapshot.add_argument("--out", type=Path, help="Путь к HTML")
    snapshot.add_argument("--json", dest="json_path", type=Path, help="Путь к JSON")
    snapshot.add_argument("--no-openspec", action="store_true", help="Собрать снимок только по файлам")

    testing = commands.add_parser("test", help="Проверки проекта")
    from .api import TEST_OPERATIONS, RUN_FIELDS
    requests = testing.add_subparsers(dest="operation", required=True)
    launch = requests.add_parser("run",help="Выполнить разрешённый набор на тестовом стенде")
    launch.set_defaults(tool="test_run")
    for key in RUN_FIELDS:
        launch.add_argument("--"+key.replace("_","-"),required=True)
    for tool, operations in TEST_OPERATIONS.items():
        for op, (required, optional) in operations.items():
            if tool=="test_record" and op in ("sync","publish"):
                continue
            request = requests.add_parser(op)
            if op in ("sync","publish"):
                request.add_argument("--write",action="store_true")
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
    doctor = commands.add_parser("doctor", help="Диагностика без изменений")
    doctor.add_argument("--change")
    doctor.add_argument("--observations", type=Path)
    doctor.add_argument(
        "--document", type=Path, action="append", default=[], dest="documents"
    )
    doctor.add_argument(
        "--skills-dir", type=Path, action="append", default=[], dest="skills"
    )
    for name in ("codex", "claude"):
        doctor.add_argument(f"--{name}-config", type=Path, dest=name)

    docs = commands.add_parser("validate", help="Проверить карту, план или матрицу")
    docs.add_argument("kind", choices=("map", "roadmap", "trace"))
    docs.add_argument("path", type=Path)
    docs.add_argument("--map", type=Path)

    delegate = commands.add_parser("delegate", help="Проверить сохранённые ответы исполнителя без обращения к модели")
    mode = delegate.add_mutually_exclusive_group(required=True)
    mode.add_argument("--contract", type=Path, help="Договор ведущего из файла JSON")
    mode.add_argument("--summary", action="store_true", help="Сводка по принятым задачам и расходу")
    delegate.add_argument("--run-tests", action="store_true",
                          help="Запустить доверенный Python-код и тесты в копии без системной изоляции")
    commands.add_parser("mcp", help="Локальный MCP по stdio")
    commands.add_parser("facts", help="Сформировать отчёт по снимку тестов и условиям из stdin без модели")
    codex = commands.add_parser("codex", help="Передать поручения JSONL в отдельную сессию Codex")
    codex.add_argument("--model", help="Модель Codex")
    codex.add_argument("--workspace-write", dest="writable", action="store_true",
                       help="Разрешить запись в рабочей папке для порученной реализации")
    init = commands.add_parser("init", help="Создать недостающие карты Spydell и дополнить .gitignore")
    for purpose in ("review", "tasks"):
        init.add_argument("--" + purpose + "-agent", dest=purpose, nargs="+", metavar="NAME",
                          help="Клиент [провайдер [модель]] либо off при отсутствии исполнителя")
    init.add_argument("--json", action="store_true", dest="init_json", help="Вывести результат в JSON")
    commands.add_parser("ids-export", help="Собрать ведомость назначенных идентификаторов")
    bundle = commands.add_parser("bundle-create", help="Записать связанные ресурсы и матрицу")
    bundle.add_argument("--request", type=Path, required=True, help="JSON с change, resources и matrix")
    commands.add_parser("transaction-recover", help="Восстановить прерванную запись набора")
    for mode in ('move-preview', 'move-apply'):
        move = commands.add_parser(mode, help="Просмотреть или применить перенос записи")
        move.add_argument('--request', type=Path, required=True)
        if mode == 'move-apply':
            move.add_argument('--version', required=True)
    ids_compare = commands.add_parser("ids-compare", help="Сравнить две ведомости идентификаторов")
    ids_compare.add_argument("--left", type=Path, required=True)
    ids_compare.add_argument("--right", type=Path, required=True)
    for name, spec in SCHEMAS.items():
        if name.startswith("test_") or name in ("init", "ids_export", "ids_compare", "config_check", "bundle_create", "transaction_recover", "move_preview", "move_apply"):
            continue
        cmd = commands.add_parser(
            "ask" if name == "ask" else "check",
            help="Найти сведения"
            if name == "ask"
            else "Проверить пакет или выбрать шаг проекта через next",
        )
        if name == "execute":
            output = cmd.add_mutually_exclusive_group()
            output.add_argument("--answer", action="store_true",
                                help="Вывести готовые размеры блоков question_plan без JSON")
            output.add_argument("--pi", action="store_true",
                                help="Подготовить поручение context или handoff для Pi")
            output.add_argument("--delegate", action="store_true", help="Подготовить поручение любого клиента в JSON")
            from .handoff import ROLES

            cmd.add_argument("--role", choices=ROLES)
            cmd.add_argument("--agent-files", "--pi-files", dest="pi_files", metavar="JSON",
                             help="Список доступных файлов и задание, - для stdin")
            output.add_argument(
                "--markdown",
                action="store_true",
                help="Вывести черновик next, matrix или report в Markdown",
            )
        for key, field in spec["properties"].items():
            options = {"default": argparse.SUPPRESS}
            if "description" in field:
                options["help"] = field["description"]
            if key == "brief":
                options.update(help=field["description"], metavar="ЦЕЛЬ")
            if key == "defer_evidence":
                options["help"] = "Отложить свидетельства; ответ остаётся неполным"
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
        reader = Reader(
            Project(args.pop("root"), args.pop("planning_root"), args.pop("store"))
        )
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
        if command == "doctor":
            from .doctor import diagnostics

            print(encode(diagnostics(reader.project, **args)))
            return 0
        if command == "delegate":
            from .delegate import evaluate, summary
            from .formats import decode_json
            from .observations import _read

            raw = sys.stdin.buffer.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError("Журнал больше 4 МБ")
            record = decode_json(raw.decode())
            if args["summary"]:
                if args["run_tests"]:
                    raise ValueError("Для сводки не запускают тесты")
                result = summary(record)
            else:
                contract = decode_json(_read(args["contract"].absolute()).decode())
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
            from .agents import configure

            data = reader.call("init", {})
            if "delegation" in data:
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
