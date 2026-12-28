"""Separate, local CLI. No implicit state, model or network access."""

from pathlib import Path

from . import sources


def configure(commands):
    cli = commands.add_parser(
        "experience", help="Analyze saved observations locally"
    )
    sub = cli.add_subparsers(dest="action", required=True)
    probe = sub.add_parser(
        "inspect", help="Identify source formats and limitations"
    )
    probe.add_argument("files", nargs="*")
    replay = sub.add_parser(
        "compare", help="Recompute a saved series without new calls"
    )
    replay.add_argument(
        "directory", metavar="SOURCE", help="Series directory, results file or archive"
    )
    report = sub.add_parser(
        "capture", help="Link a full report to a request and print it to stdout"
    )
    report.add_argument("change")
    for option in ("task", "case", "section", "build"):
        report.add_argument("--" + option)
    for name, description in {
        "preview": "Preview observations without saving state",
        "sync": "Update local state from the supplied sources",
        "status": "Show the current state and unresolved issues",
        "forget": "Remove selected sources from local state",
    }.items():
        cmd = sub.add_parser(name, help=description)
        if name != "status":
            cmd.add_argument("files", nargs="+" if name == "forget" else "*")
        if name in ("sync", "preview"):
            cmd.add_argument(
                "--series",
                action="append",
                default=[],
                metavar="SOURCE",
                help="Series directory, results file or archive to compare",
            )
        if name != "preview":
            cmd.add_argument("--state", required=True, type=Path)
        if name in ("sync", "status"):
            cmd.add_argument(
                "--interval", type=int, default=None if name == "status" else 3600
            )
        if name in ("preview", "sync"):
            cmd.add_argument(
                "--trigger", choices=("manual", "event", "schedule"), default="manual"
            )
            cmd.add_argument("--full", action="store_true")
            cmd.add_argument("--max-files", type=int, default=100)
            cmd.add_argument("--max-bytes", type=int, default=sources.MAX_BYTES)
            cmd.add_argument("--max-ms", type=int, default=5000)


def run(root, action, planning_root=None, store=None, **options):
    if planning_root or store:
        raise ValueError("Для experience укажите только --root")
    root = Path(root).resolve(strict=True)
    if action == "inspect":
        return sources.inspect(root, **options)
    try:
        if action == "compare":
            from .replay import compare

            return compare(root, options["directory"])
        if action == "capture":
            from .observations import capture

            return capture(root, **options)
        from .sync import run as cycle

        return cycle(root, action, **options)
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        RecursionError,
        AttributeError,
    ) as error:
        raise ValueError(
            "Проверьте входные данные, параметры и права доступа"
        ) from error
