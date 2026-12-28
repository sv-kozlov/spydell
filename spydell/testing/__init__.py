"""One public boundary for project testing, shared by CLI and MCP."""


def handle(project, tool, args, channel):
    from .store import load

    op = args["operation"]
    if op in ("status", "reconcile") and args.get("request_id"):
        from .leases import recover

        return recover(project, args, channel)
    if op == "sync":
        from .sync import sync

        return sync(project, args, write=tool == "test_record")
    if op == "publish":
        from .publication import publish

        return publish(project, args, write=tool == "test_record")
    if op in ("status", "report"):
        from .reporting import report

        return report(project, args)
    state = load(project, args["change"], inventory=op == "inventory")
    if op == "inventory":
        from .impact import inventory

        return inventory(project, state, args)
    if op == "plan":
        if state["mode"] == "v2":
            from .selection import select

            return select(project, state, args)
        if {"base", "suite", "view"} & args.keys():
            raise ValueError("missing_plan: use inventory")
        return {
            k: v
            for k, v in state.items()
            if k not in ("cards", "catalog", "plan", "pins")
        }
    if state["mode"] != "v2":
        raise ValueError("missing_plan")
    if tool == "test_record" and args.get("revision") != state["revision"]:
        raise ValueError("revision_mismatch")
    if op == "retest":
        from .retest import retest

        return retest(project, state, args)
    if op == "render":
        from .render import render

        if args.get("format", "markdown") not in ("markdown", "json"):
            raise ValueError("format")
        from .selection import select

        response = render(state, args)
        response["gaps"] = select(project, state, {})["gaps"]
        if response["gaps"] and "markdown" in response:
            response["markdown"] += "\n\nПробелы общего плана — " + ", ".join(
                g["code"] for g in response["gaps"]
            )
        return response
    if op == "record":
        from .record import record

        return record(project, state, args, channel)
    if op == "import":
        from .history import ingest

        return ingest(project, state, args)
    raise ValueError("unknown testing operation")
