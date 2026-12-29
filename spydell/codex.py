"""One private Codex app-server thread per process. No global hooks or disk cache."""

import hashlib
import json
import os
import subprocess
import threading
from collections import deque
from dataclasses import dataclass
from contextlib import ExitStack, contextmanager
from pathlib import Path

from .assignments import ACTIONS, PROFILES, SPECIALISTS, instruction_paths
from .formats import decode_json
from . import mcp_access, mcp_delivery
from .mcp_hints import reserve
from .self_check import SelfCheck
from .observations import ObservationCheck, PlanContext


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _interview_review(answer):
    """Return lexical signals for the CLI result, never a correctness verdict."""
    if not answer or not answer.strip():
        return None
    from .api import question_plan

    prefix = answer[:20000]
    if not prefix.strip():
        return {"scope": "lexical_only", "signals": [], "truncated": True}
    result = question_plan.plan({"review": {"draft": prefix}})["review"]
    if len(answer) > 20000:
        result["truncated"] = True
    return result if result["signals"] or result.get("truncated") else None


def _shared_context(context, documents):
    """Replace only unique, exact copies in the outgoing text. Preserve the signed view."""
    def reference(item, key):
        value = item.get(key)
        if not isinstance(value, str) or len(value) < 32:
            return item
        hits = [(path, body.index(value)) for path, body in documents.items() if value in body]
        if len(hits) != 1:
            return item
        path, pos = hits[0]
        if documents[path].find(value, pos + 1) != -1:
            return item
        ref = dict(document=path, start=pos, length=len(value))
        return item | {key: ref} if len(_json(ref).encode()) < len(_json(value).encode()) else item

    if context.get("task"):
        context["task"] = reference(context["task"], "text")
    if context.get("rows"):
        context["rows"] = [reference(row, "criteria") for row in context["rows"]]
    if context.get("requirements"):
        context["requirements"] = {k: reference(v, "rule") for k, v in context["requirements"].items()}


def _turn_text(payload, prompt, observations):
    # Keep the session-bound receipt local. Do not reorder project lists or user text.
    context = dict(payload)
    context.pop("version", None)
    route = context.pop("assignment")
    revision = context.pop("revision", None)
    parts = ["Назначение Spydell (assignment):\n" + _json(route)]
    if "spydell-interviewer" in route.get("required_skills", []):
        parts.append("Локальные сигналы готового ответа проверит клиент; не вызывай их повторно. Смысл проверь сам.")
    if observations:
        parts.append(observations.instruction())
        if observations.docs:
            _shared_context(context, observations.docs)
    if prompt:
        parts.append("Указания ведущего:\n" + prompt)
    if revision is not None:
        context["revision"] = revision
    parts.append("Поручение Spydell:\n" + _json(context))
    if isinstance(observations, PlanContext):
        parts.append("Верни только текст плана. Статусы формирует Spydell.")
    elif observations:
        parts.append("После работы верни только JSON с work и verdicts. Не заявляй о действиях без подтверждения.")
    return "\n".join(parts)


class Protocol:
    """Serialize requests while preserving notifications arriving before their replies."""

    def __init__(self, process):
        self.process = process
        self.serial = 0
        self.pending = deque()

    def send(self, message):
        self.process.stdin.write(_json(message) + "\n")
        self.process.stdin.flush()

    def read(self):
        while line := self.process.stdout.readline():
            msg = json.loads(line)
            if "id" in msg and "method" in msg:
                # A noninteractive run must never grant a permission on the user's behalf.
                self.send({"id": msg["id"], "error": {"code": -32601, "message": "Unavailable"}})
                continue
            return msg
        raise ValueError("Codex закрыл соединение")

    def request(self, method, params):
        self.serial += 1
        self.send(dict(id=self.serial, method=method, params=params))
        while True:
            msg = self.read()
            if "id" not in msg:
                self.pending.append(msg)
                continue
            if msg["id"] != self.serial or not isinstance(msg.get("result"), dict) or "error" in msg:
                error = msg.get("error") or {}
                raise ValueError(f"Codex {method} — {error.get('message', 'нет подтверждения')}")
            return msg["result"]

    def event(self):
        return self.pending.popleft() if self.pending else self.read()


def _paths(a):
    action = a.get("action")
    skills, profiles = a.get("required_skills"), a.get("profiles")
    if (action not in ACTIONS or not skills or not profiles or
            a.get("skill") != ACTIONS[action][0] or skills[0] != a["skill"] or
            not set(skills[1:]) <= set(SPECIALISTS) or not set(profiles) <= PROFILES.keys()):
        raise ValueError("Неверный состав поручения")
    return list(instruction_paths(skills, profiles))


@dataclass(frozen=True)
class _Request:
    options: dict
    prompt: str
    check: dict | None
    facts: dict | None
    planning: bool
    target: str | None

    @property
    def local(self):
        return self.facts is not None and "test_map" in self.facts


def _options(request, writable):
    """Normalize once, before choosing whether to open a Codex session."""
    opts = dict(request)
    action = opts.get("action")
    if "step" in opts and (opts.get("operation", "handoff") != "handoff" or opts["step"] is None):
        raise ValueError("invalid_arguments: ask source=catalog")
    target = mcp_delivery.step_for(action, opts.pop("step", None))
    if writable and action != "implement":
        raise ValueError("Запись доступна только для implement")
    if "self_check" in opts and (not writable or not isinstance(opts["self_check"], dict)):
        raise ValueError("self_check требует implement и --workspace-write")
    check = opts.pop("self_check", None)
    keys = opts.keys() & {"facts", "plan_context", "observation_check"}
    if len(keys) > 1:
        raise ValueError("Укажите факты только один раз")
    key = next(iter(keys), None)
    facts = opts.pop(key) if key else None
    if key and not isinstance(facts, dict):
        raise ValueError("Для фактов нужен объект")
    if key == "plan_context" and action != "plan":
        raise ValueError("plan_context доступен только для plan")
    if facts and "test_map" in facts and action != "verify":
        raise ValueError("Для test_map нужно действие verify без записи")
    planning = action == "plan" and key in ("facts", "plan_context")
    prompt = opts.pop("prompt", "")
    if (not isinstance(prompt, str) or opts.get("operation", "handoff") not in ("context", "handoff")
            or not isinstance(action, str) or action not in ACTIONS
            or not opts.get("goal") or not opts.get("task") or not opts.get("change")
            or opts.keys() - {"action", "operation", "change", "task", "profiles",
                              "goal", "criterion", "constraints", "build", "restore_context"}):
        raise ValueError("Нужны параметры context или handoff с действием и целью")
    opts["operation"] = "handoff"
    return _Request(opts, prompt, check, facts, planning, target)


def _local_turn(reader, request):
    opts = request.options
    view = reader.call("execute", opts)
    if not view.get("complete") or view.get("issues") or not view.get("version") or not view.get("assignment"):
        raise ValueError(f"Неполное поручение — {view.get('issues', [])}")
    result = ObservationCheck(reader.project.root, request.facts).facts()
    return dict(result, version=view["version"], prompt_ignored=bool(request.prompt))


class Harness:
    """Load instructions from the local Reader and evidence from explicit project inputs."""

    def __init__(self, rpc, thread, writable=False):
        self.rpc = rpc
        self.thread = thread
        self.writable = writable
        self.previous = None
        self.loaded = {}
        self.provided = {}
        self.generation = 0
        self.bindings = {}
        self.declarations = {}

    def compacted(self, event):
        params = event.get("params", {})
        if params.get("threadId") != self.thread:
            return False
        if event.get("method") == "thread/compacted" or (
            event.get("method") == "item/completed"
            and params["item"]["type"] == "contextCompaction"
        ):
            self.generation += 1
            self.previous = None
            self.loaded.clear()
            self.provided.clear()
            self.bindings.clear()
            self.declarations.clear()
            return True
        return False

    def prepare(self, view):
        if not view.get("complete") or view.get("issues") or not view.get("version") or not view.get("assignment"):
            raise ValueError(f"Неполное поручение — {view.get('issues', [])}")
        a = view["assignment"].copy()
        paths = _paths(a)
        docs, sources = a.pop("instructions", {}), a.pop("sources", {})
        if view.get("mode") == "unchanged":
            if view["version"] != self.previous or not self.loaded.keys() >= set(paths):
                raise ValueError("Требуется полное поручение после смены контекста")
            sources = {k: self.loaded[k][0] for k in paths}
        elif (set(paths) != docs.keys() or docs.keys() != sources.keys()
              or any(not docs[k].strip() or hashlib.sha256(docs[k].encode()).hexdigest() != sources[k]
                     for k in paths)):
            raise ValueError("Не совпадают состав или отпечатки инструкций")
        sent = {k: sources[k] for k in paths if k not in self.loaded or self.loaded[k][0] != sources[k]}
        if sent:
            text = "Spydell. Инструкции для следующего поручения. Применяй только назначенные версии.\n"
            text += "\n".join(f"Файл {k}\n{docs[k]}" for k in sent)
            self.rpc.request("thread/inject_items", {
                "threadId": self.thread, "items": [{"type": "message", "role": "user",
                "content": [{"type": "input_text", "text": text}]}],
            })
            self.loaded.update({k: (sent[k], docs[k]) for k in sent})
        receipt = dict(generation=self.generation, sent=sent,
                       reused={k: sources[k] for k in paths if k not in sent})
        a.update(delivery="codex", loading_rule=(
            "Codex уже получил полные тексты всех назначенных навыков и профилей. "
            "Примени их из контекста. Не открывай эти файлы повторно."
        ))
        return dict(view, assignment=a), receipt

    def confirm(self, view, receipt):
        if receipt["generation"] == self.generation:
            self.previous = view["version"]

    def rereads(self, output):
        return [k for k, (_, text) in self.loaded.items() if text.strip() in output]

    def _finish(self, turn_id, on_item, *, final_only=False):
        messages, commands, duplicates, usage = [], 0, [], None
        compacted = False
        while True:
            event = self.rpc.event()
            p = event.get("params", {})
            if p.get("threadId") != self.thread:
                continue
            if self.compacted(event):
                compacted = True
            method = event.get("method")
            if method == "turn/completed" and (turn_id is None or p["turn"]["id"] == turn_id):
                if p["turn"]["status"] != "completed":
                    raise ValueError("Codex не завершил запрос. Сверьте состояние перед повтором.")
                break
            if turn_id and p.get("turnId") != turn_id:
                continue
            if method == "thread/tokenUsage/updated":
                usage = p["tokenUsage"]["total"]
            if method == "item/completed":
                item = p["item"]
                if on_item:
                    on_item(item)
                if item["type"] == "commandExecution":
                    commands += 1
                    duplicates.extend(self.rereads(item.get("aggregatedOutput") or ""))
                elif item["type"] == "agentMessage":
                    messages.append(item["text"])
        if final_only:
            messages = messages[-1:]
        return dict(answer="\n".join(messages), commands=commands, rereads=duplicates,
                    compacted=compacted, usage_total=usage)

    def compact(self):
        self.rpc.request("thread/compact/start", {"threadId": self.thread})
        result = self._finish(None, None)
        if not result["compacted"]:
            raise ValueError("Codex не подтвердил сжатие")
        return result

    def turn(self, reader, request, *, on_item=None):
        job = _options(request, self.writable)
        if job.local:
            return _local_turn(reader, job)
        return self._turn(reader, job, on_item)

    def _turn(self, reader, job, on_item=None):
        opts, prompt = job.options.copy(), job.prompt
        check = None
        opts.update(session=self.thread, recipient="codex", include_instructions=True)
        if self.previous:
            opts["previous"] = self.previous
        if self.writable:
            view, guard = reader.prepare_write(opts)
            if opts["task"] not in view.get("candidates", []):
                raise ValueError("Допуск задачи изменился")
        else:
            view = reader.call("execute", opts)
        if job.check is not None:
            check = SelfCheck(reader.project.root, job.check)
            prompt += "\n" + check.instruction()
        observations = None
        if job.planning:
            bindings = self.bindings if view.get("mode") == "unchanged" else view
            observations = PlanContext(reader.project.root, job.facts, self.provided,
                                       view=bindings, cache=self.declarations)
        elif job.facts is not None:
            observations = ObservationCheck(reader.project.root, job.facts, self.provided)
        payload, receipt = self.prepare(view)
        project = reader.project
        policy = mcp_access.load(project)
        with reserve(policy.scope, self.thread, opts["recipient"],
                     roots=(project.root, project.planning)) as delivery:
            payload = mcp_delivery.attach(payload, job.target, policy, delivery,
                                          restore=opts.get("restore_context", False), assignment=opts)
            text = _turn_text(payload, prompt, observations)
            params = dict(threadId=self.thread, effort="medium", input=[dict(type="text", text=text)])
            if job.planning and not observations._current():
                raise ValueError("Материалы плана изменились до старта")
            if self.writable:
                guard()
            if payload.get("hints") and mcp_access.load(project).version != policy.version:
                raise ValueError("Права на подсказки изменились до старта")

            def completed(item):
                mcp_delivery.receive_page(delivery, item, policy)
                if on_item:
                    on_item(item)

            started = self.rpc.request("turn/start", params)
            result = self._finish(started["turn"]["id"], completed, final_only=bool(observations))
            if not result["compacted"]:
                self.confirm(view, receipt)
                if not delivery.confirm() and delivery.reason == "history_unavailable":
                    receipt["hint_issue"] = delivery.reason
                if view.get("mode") != "unchanged":
                    self.bindings = dict(rows=view.get("rows", []), places=view.get("places", {}))
        if check:
            result["self_check"] = check.run(self.rpc)
        if observations:
            result.update(observations.evaluate(result["answer"]))
            if not result["compacted"]:
                self.provided.update(observations.hashes)
        if "spydell-interviewer" in view["assignment"].get("required_skills", []):
            if review := _interview_review(result["answer"]):
                result["interview_review"] = review
        return dict(result, delivery=receipt, version=view["version"], mode=view["mode"],
                    delivery_ok=not result["compacted"] and not result["rereads"], authorized=False)


@contextmanager
def session(project, model=None, writable=False):
    """Own a fresh ephemeral thread. Instruction receipts expire with it. Command marks remain scoped to it."""
    with subprocess.Popen(["codex", "app-server"], cwd=project.root, text=True,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            rpc = Protocol(proc)
            rpc.request("initialize", dict(clientInfo=dict(name="spydell", version="1"),
                                          capabilities=dict(experimentalApi=True)))
            rpc.send(dict(method="initialized", params={}))
            args = dict(cwd=str(project.root), ephemeral=True, approvalPolicy="never",
                        sandbox="workspace-write" if writable else "read-only")
            if model:
                args["model"] = model
            thread = rpc.request("thread/start", args)
            if Path(thread["cwd"]).resolve() != project.root:
                raise ValueError("Codex выбрал другой каталог")
            if thread["sandbox"]["type"] != ("workspaceWrite" if writable else "readOnly"):
                raise ValueError("Codex не подтвердил запрошенный режим рабочей папки")
            yield Harness(rpc, thread["thread"]["id"], writable)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def run(reader, stream, model, writable):
    failed = False
    client = None
    with ExitStack() as stack:
        for line in stream:
            request = decode_json(line)
            if not isinstance(request, dict):
                raise ValueError("Ожидается объект JSON в каждой строке")
            job = None if request == {"compact": True} else _options(request, writable)
            if job and job.local:
                result = _local_turn(reader, job)
            else:
                if client is None:
                    client = stack.enter_context(session(reader.project, model, writable))
                timer = threading.Timer(600, client.rpc.process.kill)
                timer.start()
                try:
                    result = client.compact() if job is None else client._turn(reader, job)
                finally:
                    timer.cancel()
            if any(result.get(k, {}).get("status") == "failed"
                   for k in ("self_check", "observation_check")):
                failed = True
            print(_json(result), flush=True)
    return int(failed)
