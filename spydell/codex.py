"""One private Codex app-server thread per process. No global hooks or disk cache."""

import hashlib
import json
import os
import subprocess
import threading
from collections import deque
from contextlib import ExitStack, contextmanager
from pathlib import Path

from .assignments import ACTIONS, PROFILES, SPECIALISTS
from .formats import decode_json
from .self_check import SelfCheck
from .observations import ObservationCheck


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _turn_text(payload, prompt, observations):
    # Keep the session-bound receipt local. Do not reorder project lists or user text.
    context = dict(payload)
    context.pop("version", None)
    route = context.pop("assignment")
    revision = context.pop("revision", None)
    parts = ["Назначение Spydell (assignment):\n" + _json(route)]
    if observations:
        parts.append(observations.instruction())
    if prompt:
        parts.append("Указания ведущего:\n" + prompt)
    if revision is not None:
        context["revision"] = revision
    parts.append("Поручение Spydell:\n" + _json(context))
    if observations:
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
    return [f"{s}/SKILL.md" for s in skills] + [
        f"spydell/references/profiles-{p}.md" for p in profiles
    ]


def _options(request, writable):
    opts = dict(request)
    if "self_check" in opts and not writable:
        raise ValueError("self_check требует implement и --workspace-write")
    check_spec = opts.pop("self_check", None)
    observation_spec = opts.pop("observation_check", None)
    prompt = opts.pop("prompt", "")
    if (not isinstance(prompt, str) or opts.get("operation") not in ("context", "handoff")
            or not isinstance(opts.get("action"), str) or opts["action"] not in ACTIONS
            or not opts.get("goal") or not opts.get("task") or not opts.get("change")
            or opts.keys() - {"action", "operation", "change", "task", "profiles",
                              "goal", "criterion", "constraints", "build", "restore_context"}):
        raise ValueError("Нужны параметры context или handoff с действием и целью")
    return opts, check_spec, observation_spec, prompt


def _named_report(request):
    spec = request.get("observation_check")
    return isinstance(spec, dict) and "test_map" in spec


def _local_turn(reader, request, writable):
    opts, _, spec, prompt = _options(request, writable)
    if opts["action"] != "verify" or writable:
        raise ValueError("Для test_map нужно действие verify без записи")
    view = reader.call("execute", opts)
    if not view.get("complete") or view.get("issues") or not view.get("version") or not view.get("assignment"):
        raise ValueError(f"Неполное поручение — {view.get('issues', [])}")
    result = ObservationCheck(reader.project.root, spec).facts()
    return dict(result, version=view["version"], prompt_ignored=bool(prompt))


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
        if _named_report(request):
            return _local_turn(reader, request, self.writable)
        opts, check_spec, observation_spec, prompt = _options(request, self.writable)
        check = None
        if self.writable:
            if opts["action"] != "implement":
                raise ValueError("Запись доступна только для implement")
            gate = reader.call("execute", dict(operation="action", action="implement",
                               **{k: opts[k] for k in ("change", "task", "build") if k in opts}))
            if not gate.get("strict_valid") or opts.get("task") not in gate.get("candidates", []):
                raise ValueError("Нет допуска к реализации задачи")
        opts.update(session=self.thread, recipient="codex", include_instructions=True)
        if self.previous:
            opts["previous"] = self.previous
        view = reader.call("execute", opts)
        if self.writable and opts["task"] not in view.get("candidates", []):
            raise ValueError("Допуск задачи изменился")
        if "self_check" in request:
            check = SelfCheck(reader.project.root, check_spec)
            prompt += "\n" + check.instruction()
        observations = None
        if "observation_check" in request:
            observations = ObservationCheck(reader.project.root, observation_spec, self.provided)
        payload, receipt = self.prepare(view)
        text = _turn_text(payload, prompt, observations)
        params = dict(threadId=self.thread, effort="medium", input=[dict(type="text", text=text)])
        started = self.rpc.request("turn/start", params)
        result = self._finish(started["turn"]["id"], on_item, final_only=bool(observations))
        if not result["compacted"]:
            self.confirm(view, receipt)
        if check:
            result["self_check"] = check.run(self.rpc)
        if observations:
            result.update(observations.evaluate(result["answer"]))
            if not result["compacted"]:
                self.provided.update(observations.hashes)
        return dict(result, delivery=receipt, version=view["version"], mode=view["mode"],
                    delivery_ok=not result["compacted"] and not result["rereads"], authorized=False)


@contextmanager
def session(project, model=None, writable=False):
    """Own a fresh ephemeral thread. Closing it discards all delivery receipts."""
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
            if _named_report(request):
                result = _local_turn(reader, request, writable)
            else:
                if client is None:
                    client = stack.enter_context(session(reader.project, model, writable))
                timer = threading.Timer(600, client.rpc.process.kill)
                timer.start()
                try:
                    result = (client.compact() if request == {"compact": True}
                              else client.turn(reader, request))
                finally:
                    timer.cancel()
            if any(result.get(k, {}).get("status") == "failed"
                   for k in ("self_check", "observation_check")):
                failed = True
            print(_json(result), flush=True)
    return int(failed)
