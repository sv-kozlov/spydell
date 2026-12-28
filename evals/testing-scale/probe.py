"""Instrument the actual Spydell process, including a persistent MCP server."""

import atexit
import os
import resource
import runpy
import sys
import time
from pathlib import Path

log = Path(os.environ["SCALE_LOG"]).open("a", buffering=1)  # noqa: SIM115 - audit remains active through atexit
atexit.register(log.close)


def audit(event, args):
    if event == "open" and not isinstance(args[0], int):
        if "foreign-proof" in os.fsdecode(args[0]):
            print("attachment", file=log)
    elif event in (
        "socket.connect",
        "socket.getaddrinfo",
        "socket.sendto",
        "os.system",
    ):
        print("provider", file=log)
        raise PermissionError("offline measurement")
    elif event == "subprocess.Popen":
        if args[0] == "git":
            return
        if not (
            args[0] == str(Path(sys.executable).resolve())
            and list(args[1][1:4]) == ["-I", "-S", "-B"]
            and len(args[1]) == 5
            and Path(args[1][4]).name == "adapter.py"
        ):
            print("provider", file=log)
            raise PermissionError("unexpected external process")


@atexit.register
def memory():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print("rss", peak if sys.platform == "darwin" else peak * 1024, file=log)


sys.addaudithook(audit)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
if sys.argv[3:5] != ["test", "import"]:
    from spydell.testing import history

    decode = history.decode_json

    def observe_run(raw, **kwargs):
        if "foreign-proof.log" in raw:
            print("foreign_run", file=log)
        return decode(raw, **kwargs)

    history.decode_json = observe_run

if sys.argv[1:] == ["--control"]:
    import socket
    from contextlib import suppress

    with suppress(FileNotFoundError):
        Path(log.name).with_name("foreign-proof.log").read_bytes()
    with suppress(PermissionError):
        socket.getaddrinfo("localhost", 80)
    history.decode_json('{"proof":"foreign-proof.log"}')
    raise SystemExit(0)

if "run" in sys.argv or "inventory" in sys.argv:
    from spydell.testing import impact, leases, runner

    stages = {
        leases.reserve.__code__: "reserve",
        runner._phase.__code__: "adapter",
        impact._reach.__code__: "graph",
    }
    starts = {}

    def begin(code, offset):
        starts[code] = time.perf_counter()

    def finish(code, offset, result):
        print(
            "stage",
            stages[code],
            (time.perf_counter() - starts.pop(code)) * 1000,
            file=log,
        )

    monitor = sys.monitoring
    monitor.use_tool_id(monitor.PROFILER_ID, "scale")
    monitor.register_callback(monitor.PROFILER_ID, monitor.events.PY_START, begin)
    monitor.register_callback(monitor.PROFILER_ID, monitor.events.PY_RETURN, finish)
    for code in stages:
        monitor.set_local_events(
            monitor.PROFILER_ID,
            code,
            monitor.events.PY_START | monitor.events.PY_RETURN,
        )

runpy.run_module("spydell", run_name="__main__")
