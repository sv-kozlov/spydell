"""Entry points. Only the host process selects root and store."""

import argparse
import json
import sys
from pathlib import Path

from .core import SCHEMAS, Reader
from .state import Project


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


async def serve(reader):
    import asyncio

    from mcp import types
    from mcp.server import Server
    from mcp.server.stdio import stdio_server

    from .doctor import PACKAGE, package_info

    build = package_info(PACKAGE)
    server = Server("spydell", version=build["version"] + "+" + build["build"])

    @server.list_tools()
    async def tools():
        descriptions = {
            "ask": "Найти контекст и источники в проекте. paths — относительные пути, previous — версия ответа для той же session и recipient.",
            "execute": "next без change выбирает работу по проекту, с change уточняет шаг пакета. Для остальных операций change обязателен. context и handoff по task, matrix и report по пакету или задаче. Только чтение.",
        }
        return [
            types.Tool(
                name=k,
                description=descriptions[k],
                inputSchema=v,
                annotations=types.ToolAnnotations(
                    readOnlyHint=True, openWorldHint=False
                ),
            )
            for k, v in SCHEMAS.items()
        ]

    @server.call_tool()
    async def call(name, arguments):
        result = await asyncio.to_thread(reader.call, name, arguments)
        return [types.TextContent(type="text", text=encode(result))]

    async with stdio_server() as (input_stream, output_stream):
        await server.run(
            input_stream, output_stream, server.create_initialization_options()
        )


def parser():
    cli = argparse.ArgumentParser(
        prog="spydell", description="Чтение проекта и отдельная команда внешнего ревью"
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

    commands.add_parser("mcp", help="Локальный MCP по stdio")
    for name, spec in SCHEMAS.items():
        cmd = commands.add_parser(
            "ask" if name == "ask" else "check",
            help="Найти сведения"
            if name == "ask"
            else "Проверить пакет или выбрать шаг проекта через next",
        )
        if name == "execute":
            cmd.add_argument(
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
            if key in {"question", "operation"}:
                cmd.add_argument(key, **options)
            else:
                cmd.add_argument(
                    "--" + ("path" if key == "paths" else key.replace("_", "-")),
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
            from .review import run

            print(encode(run(args)))
            return 0
        reader = Reader(
            Project(args.pop("root"), args.pop("planning_root"), args.pop("store"))
        )
        if command == "doctor":
            from .doctor import diagnostics

            print(encode(diagnostics(reader.project, **args)))
            return 0
        if command == "mcp":
            import asyncio

            asyncio.run(serve(reader))
        else:
            render = args.pop("markdown", False)
            if render and "brief" in args:
                raise ValueError("Для краткой сверки уберите --markdown")
            if render and args.get("operation") not in ("matrix", "report", "next"):
                raise ValueError("--markdown допустим для next, matrix и report")
            data = reader.call("ask" if command == "ask" else "execute", args)
            if render:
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
