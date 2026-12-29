"""Public MCP boundary. The CLI continues to use the subject schemas."""

import asyncio

from jsonschema import Draft202012Validator
from mcp import types

from contextlib import contextmanager, ExitStack

from . import api, mcp_access, interview, mcp_delivery
from .mcp_catalog import REGISTRY
from mcp.server import Server
from mcp.server.stdio import stdio_server

from .formats import encode
from .doctor import PACKAGE, package_info

EXECUTE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["operation", "arguments"],
    "properties": {
        "operation": {"type": "string", "minLength": 1},
        "arguments": {"type": "object"},
        "contract": {"type": "string", "minLength": 1},
    },
}


class RequestError(ValueError):
    def __init__(self, code, key, field, hint="ask source=catalog for this operation"):
        self.detail = {"code": code, "operation": key, "field": field, "hint": hint}
        super().__init__(encode(self.detail))


def _typed_numbers(value, schema):
    """JSON Schema accepts 2.0 as an integer. Preserve untyped user data."""
    if schema.get("type") == "integer" and isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict) and "properties" in schema:
        fields = schema["properties"]
        return {k: _typed_numbers(v, fields[k]) if k in fields else v for k, v in value.items()}
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        return [_typed_numbers(item, schema["items"]) for item in value]
    return value


def resolve(name, request):
    if name == "execute":
        if not isinstance(request, dict):
            raise RequestError("invalid_arguments", "", "arguments", "Send an object with operation and arguments.")
        key = request.get("operation")
        error = next(Draft202012Validator(EXECUTE).iter_errors(request), None)
        if error:
            if not isinstance(key, str) or not key.strip():
                raise RequestError("invalid_arguments", "", "operation", "Provide a non-empty operation name.")
            if error.validator == "additionalProperties":
                extra = next(k for k in request if k not in EXECUTE["properties"])
                raise RequestError("invalid_arguments", key, extra, f"Remove the extra field {extra}.")
            if list(error.path) == ["contract"]:
                raise RequestError("invalid_arguments", key, "contract", "Use the contract string from ask or omit contract.")
            raise RequestError("invalid_arguments", key, "arguments", "Provide arguments as an object.")
        args = request["arguments"].copy()
    else:
        key = (
            "catalog" if name == "ask" and request.get("source") == "catalog" else name
        )
        args = request.copy()
    entry = REGISTRY.get(key)
    if entry is None or entry.tool != name:
        if key == "read":
            raise RequestError("unknown_operation", key, "operation",
                               "For a file or decision use ask with question and paths at the top level.")
        raise RequestError("unknown_operation", key, "operation")
    if name == "execute" and request.get("contract", entry.version) != entry.version:
        raise RequestError("contract_changed", key, "contract")
    error = next(Draft202012Validator(entry.schema).iter_errors(args), None)
    if error:
        field = ".".join(map(str, error.path))
        if error.validator == "required" and isinstance(error.instance, dict):
            missing = next(k for k in error.validator_value if k not in error.instance)
            field = f"{field}.{missing}" if field else missing
            hint = f"Supply {field}. See ask source=catalog operation={key}."
            if key == "summary" and missing == "build":
                hint = "Supply build for summary. Without a build use action with change and action=verify."
            raise RequestError("invalid_arguments", key, field, hint)
        if error.validator == "additionalProperties" and isinstance(error.instance, dict):
            extra = next((k for k in error.instance if k not in error.schema.get("properties", {})), None)
            if extra:
                field = f"{field}.{extra}" if field else extra
                raise RequestError("invalid_arguments", key, field, f"Remove the extra field {field}.")
        raise RequestError("invalid_arguments", key, field or "arguments")
    if key == "catalog" and "change" in args:
        from .state import identifier

        try:
            identifier(args["change"])
        except ValueError as exc:
            raise RequestError("invalid_arguments", key, "change", "Use the OpenSpec change name.") from exc
    if "proposed" in args and "task" in args and args["proposed"] != args["task"]:
        raise RequestError(
            "invalid_arguments",
            key,
            "proposed",
            entry.schema["properties"]["proposed"]["description"],
        )
    return key, entry, _typed_numbers(args, entry.schema)


class PermissionRequired(RequestError):
    """Only the initial check can request permission, before starting an operation."""


def _deny(key, error=RequestError):
    raise error(
        "access_denied",
        key,
        "operation",
        "Write or read access denied. Respect the current restrictions.",
    )


async def request_write_access(project, key, args, session):
    """Ask the client directly; model-supplied arguments never constitute consent."""
    from .state import Project

    capabilities = session.client_params.capabilities.elicitation if session.client_params else None
    if capabilities is None or (capabilities.form is None and capabilities.url is not None):
        return False
    policy = mcp_access.load(project)
    rule = mcp_access._rule(key, args)
    entry = REGISTRY.get(key)
    if (policy.error or rule not in mcp_access.RULES or not entry or entry.access(args) != "write"
            or any(rule == denied or rule.startswith(denied + ".") for denied in policy.deny)):
        return False
    future = mcp_access.preview(policy, "mode", "full")
    if not future.allowed(key, args) or policy.allowed(key, args):
        return False
    lines = ["Дать Spydell полный доступ только к этому проекту?",
             f"Проект {str(project.root)!r}"]
    if project.planning != project.root:
        lines.append(f"Планирование {str(project.planning)!r}")
    lines.extend([
        f"Хранилище {project.store or 'default'} · {policy.mode} → full",
        f"Сейчас выполнится {rule}.",
        "Все операции записи через execute, включая новые, будут доступны во всех сессиях до отзыва.",
        "Условия запуска тестов сохраняются.",
    ])
    if key == "dashboard.open":
        lines.append("Дашборд запустит локальный HTTP-сервер с документами проекта и может открыть браузер.")
    if policy.deny:
        lines.append("Сохранятся запреты на " + ", ".join(sorted(policy.deny)))
    try:
        response = await session.elicit_form("\n".join(lines), {
            "type": "object", "properties": {"confirm_full": {"type": "boolean", "title": "Разрешить полный доступ к проекту"}},
            "required": ["confirm_full"],
        })
    except Exception:
        return False
    if response.action != "accept" or not isinstance(response.content, dict) or response.content.get("confirm_full") is not True:
        return False
    mcp_access.save(project, policy, future,
                    resolve_project=lambda: Project(project.root, project.planning, project.store))
    return True


@contextmanager
def _guard(project, policy, key, args):
    from .storage import locked_operation

    with ExitStack() as stack:
        try:
            stack.enter_context(locked_operation(project.planning))
            current = stack.enter_context(mcp_access.locked(project))
        except (OSError, ValueError):
            _deny(key)
        if current.version != policy.version or not current.allowed(key, args):
            _deny(key)
        yield


def dispatch(reader, name, request):
    key, entry, args = resolve(name, request)
    policy = mcp_access.load(reader.project)
    if not policy.allowed(key, args):
        _deny(key, PermissionRequired)
    view = mcp_access.visibility(policy, key, args)
    if view == "restricted":
        if args.get("cursor"):
            raise RequestError("stale_cursor", key, "cursor")
        result = dict(restricted=True, evidence_complete=False, complete=False)
        if key == "summary":
            result.update(change=args["change"], build=args["build"], authorized=False)
        return result
    if view == "status":
        try:
            result = _perform(reader, policy, key, entry, args, status_only=True)
        except (ValueError, KeyError, OSError) as exc:
            raise RequestError("status_unavailable", key, "arguments") from exc
        if "request_id" in args:
            result = dict(request_id=args["request_id"], state=result["state"])
        else:
            result = dict(
                **{
                    k: result[k]
                    for k in ("change", "build", "revision", "source")
                    if k in result
                },
                restricted=True,
                state={True: "complete", False: "incomplete"}.get(
                    result.get("complete"), "unknown"
                ),
            )
    else:
        result = _perform(reader, policy, key, entry, args)
    if (
        entry.access(args) == "read"
        and mcp_access.load(reader.project).version != policy.version
    ):
        _deny(key)
    return result


def _perform(reader, policy, key, entry, args, *, status_only=False):
    if key in ("history.query", "history.record", "knowledge", "git.diff"):
        from . import history, semantic
        with reader.lock:
            if key == "history.record":
                with _guard(reader.project, policy, key, args):
                    return history.run(reader.project, "record", **args)
            if key == "history.query":
                return history.run(reader.project, **args)
            if reader.project.store:
                raise ValueError("Для этой операции нужен корень Git")
            operation = semantic.report if key == "knowledge" else semantic.compare
            return operation(reader.project.planning, **args)
    if key == "dashboard.open":
        from .dashboard import LiveDashboard

        project = reader.project

        def authorized():
            current = mcp_access.load(project)
            return current.scope == policy.scope and current.allowed(key, {})

        with reader.lock:
            if not authorized():
                _deny(key)
            if reader.dashboard is None:
                reader.dashboard = LiveDashboard(project, authorized)
            return reader.dashboard.open(args.get("no_open", False))
    if key == "summary":
        from .mcp_pages import page

        result, rows, snapshot = reader.summary(args["change"], args["build"])
        try:
            return dict(
                result,
                **page(
                    rows,
                    args,
                    [
                        policy.version,
                        reader.page_scope,
                        snapshot,
                        entry.version,
                        result,
                    ],
                ),
            )
        except ValueError as exc:
            raise RequestError(
                "stale_cursor", key, "cursor", "Refresh the summary."
            ) from exc
    if key == "catalog":
        from .mcp_discovery import discover

        try:
            return discover(
                args, policy.allowed, [policy.version, str(reader.page_scope)]
            )
        except ValueError as exc:
            if (
                str(exc) == "invalid_arguments"
                and args.get("operation")
                and (args.get("stage") or args.get("step"))
            ):
                raise RequestError(
                    "invalid_arguments",
                    args["operation"],
                    "filter",
                    "Filter does not apply. Request this operation without stage or step.",
                ) from exc
            raise RequestError(str(exc), key, "filter") from exc
    if args.get("session") and policy.stamp != "absent":
        from .context import digest

        args["session"] = digest([policy.version, args["session"]])
    target = None
    if key == "handoff":
        try:
            target = mcp_delivery.step_for(args.get("action"), args.pop("step", None))
        except ValueError as exc:
            raise RequestError(
                "invalid_arguments", key, "step", "Check the steps for this stage."
            ) from exc
    if entry.operation:
        args["operation"] = entry.operation
    try:
        api.validate(entry.handler, args)
    except ValueError as exc:
        raise RequestError("invalid_arguments", key, "arguments") from exc
    guard = (
        _guard(reader.project, policy, key, args)
        if entry.access(args) == "write"
        else None
    )
    result = reader.call(
        entry.handler, args, channel="mcp", effect_guard=guard, status_only=status_only
    )
    if key == "project.init" and "delegation" in result:
        result["delegation"]["mcp"] = mcp_access.describe(policy)
    return mcp_delivery.attach(result, target, policy) if target else result


async def serve(reader):
    build = package_info(PACKAGE)
    server = Server("spydell", version=build["version"] + "+" + build["build"])

    @server.list_tools()
    async def tools():
        search = api.SCHEMAS["ask"]["properties"]
        fields = {
            **search,
            "source": {"enum": [*search["source"]["enum"], "catalog"]},
            "stage": api.TEXT,
            "step": api.TEXT,
            "operation": api.TEXT,
        }
        return [
            types.Tool(
                name="ask",
                description="Search project, code or guides with question. For commands use source=catalog with stage, step, question or operation. Pass change for a scoped example. Omit previous to restore context.",
                inputSchema={
                    "type": "object",
                    "additionalProperties": False,
                    "properties": fields,
                },
                annotations=types.ToolAnnotations(
                    readOnlyHint=True, openWorldHint=False
                ),
            ),
            types.Tool(
                name="execute",
                description="Run one operation with arguments. Use the exact OpenSpec package name in arguments.change, task and case for their IDs. Use ask source=catalog for fields. Permissions and revisions apply. No test launch or shell.",
                inputSchema=EXECUTE,
                annotations=types.ToolAnnotations(
                    readOnlyHint=False, openWorldHint=False
                ),
            ),
            types.Tool(
                name="test_run",
                description="Run a locally authorized test suite in the selected environment.",
                inputSchema=api.SCHEMAS["test_run"],
                annotations=types.ToolAnnotations(
                    readOnlyHint=False, openWorldHint=True
                ),
            ),
            interview.tool(),
        ]

    @server.list_resources()
    async def resources():
        return [interview.resource()]

    @server.read_resource()
    async def read(uri):
        return interview.read(uri)

    @server.call_tool(validate_input=False)
    async def call(name, arguments):
        if name == interview.NAME:
            _, _, normalized = resolve(name, arguments)
            return await asyncio.to_thread(interview.show, normalized, reader.project)
        try:
            result = await asyncio.to_thread(dispatch, reader, name, arguments)
        except PermissionRequired:
            if name != "execute":
                raise
            key, _, args = resolve(name, arguments)
            if not await request_write_access(reader.project, key, args, server.request_context.session):
                raise
            result = await asyncio.to_thread(dispatch, reader, name, arguments)
        key = (
            arguments.get("operation")
            if name == "execute"
            else (
                "catalog"
                if name == "ask" and arguments.get("source") == "catalog"
                else name
            )
        )
        meta = mcp_delivery.metadata(key, result)
        if key == "catalog" and meta:
            meta["spydell/page"] = reader.page_scope
        content = [types.TextContent(type="text", text=encode(result))]
        if key == "question_plan" and "answer" in result:
            return types.CallToolResult(content=content, structuredContent=result)
        return types.CallToolResult(content=content, _meta=meta or None)

    try:
        async with stdio_server() as (input_stream, output_stream):
            await server.run(
                input_stream, output_stream, server.create_initialization_options()
            )
    finally:
        if reader.dashboard is not None:
            reader.dashboard.close()
            reader.dashboard = None
