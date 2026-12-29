"""Separate, local CLI. No implicit state, model or network access."""

from pathlib import Path

from . import sources


def configure(commands):
    cli = commands.add_parser(
        "experience", help="Analyze saved observations or benchmark read-only Codex tasks"
    )
    sub = cli.add_subparsers(dest="action", required=True)
    bench = sub.add_parser("benchmark", help="Compare file reads and Spydell on the same questions")
    bench.add_argument("--change", required=True)
    inputs = bench.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--question", help="Read-only question")
    inputs.add_argument("--sample", type=int, help="Prepare up to N task questions from the matrix")
    inputs.add_argument("--suite", help="Relative path to JSON array of questions and expected terms")
    bench.add_argument("--expect", action="append", default=[], help="Required answer text, repeatable")
    bench.add_argument("--file", dest="files", action="append", default=[], help="Extra document, relative to root")
    bench.add_argument("--repeat", type=int, default=1)
    bench.add_argument("--with-guide", action="store_true", help="Include file reads with Spydell instructions")
    bench.add_argument("--expected", help="Manifest hash from preview, required with --run")
    bench.add_argument("--model", help="Codex model for both sides")
    bench.add_argument("--run", dest="execute", action="store_true",
                       help="Start live Codex sessions with the selected documents. Default is local preview.")
    score = sub.add_parser("score", help="Recompute a benchmark locally after reviewing both answers")
    score.add_argument("report", help="Saved JSON from experience benchmark")
    score.add_argument("--verdict", required=True, nargs="+", help="both, all, neither or accepted sides joined by +")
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
    if action == "score":
        from .benchmark import score

        return score(root, **options)
    if action == "benchmark":
        from .benchmark import benchmark

        return benchmark(root, **options)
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
