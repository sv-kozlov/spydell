"""Check Codex's own hook verdict before a session. No model or trust changes."""

import argparse
import json
from pathlib import Path
import subprocess
import threading


PLUGIN = "spydell-plan-hook@spydell"


def inspect_hooks(cwd):
    with subprocess.Popen(
        ["codex", "app-server"], cwd=cwd, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    ) as proc:
        def request(method, params, number=None):
            message = {"method": method, "params": params}
            if number is not None:
                message["id"] = number
            print(json.dumps(message), file=proc.stdin, flush=True)
            if number is not None:
                for line in proc.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == number:
                        return reply["result"]
                raise ValueError("Codex did not respond")

        timer = threading.Timer(15, proc.kill)
        timer.start()
        try:
            request("initialize", {
                "clientInfo": {"name": "spydell_hook_check", "version": "1"},
                "capabilities": {"experimentalApi": True},
            }, 1)
            request("initialized", {})
            return request("hooks/list", {"cwds": [str(cwd)]}, 2)
        finally:
            timer.cancel()
            proc.terminate()


def verdict(reply, cwd):
    entry, = reply["data"]
    if Path(entry["cwd"]).resolve() != cwd or entry["errors"]:
        return "unknown"
    hooks = [h for h in entry["hooks"] if h.get("pluginId") in (PLUGIN, "spydell@spydell")
             and h["eventName"] == "sessionStart"]
    if not hooks:
        return "missing"
    if len(hooks) != 1 or hooks[0]["pluginId"] != PLUGIN:
        return "unknown"
    hook = hooks[0]
    if hook["enabled"] is not True:
        return "disabled"
    trust = hook["trustStatus"]
    if trust not in ("trusted", "managed"):
        return trust if trust in ("modified", "untrusted") else "unknown"
    if not any((p / "openspec/changes").is_dir() for p in (cwd, *cwd.parents)):
        return "outside"
    return "ready"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, nargs="?", default=Path.cwd())
    cwd = parser.parse_args().project.resolve()
    try:
        status = verdict(inspect_hooks(cwd), cwd)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        status = "unknown"
    print(PLUGIN, "SessionStart:", status)
    return 0 if status == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
