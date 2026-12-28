"""Plan matched trials and reconcile two independent sources before aggregation."""

import json
from collections import Counter
from hashlib import sha256
from uuid import uuid4

TASKS = (
    (
        "routine",
        "lookup",
        "Найди принятое решение и проверь задачу по известному имени.",
        "Есть исходный адрес, причина блокировки и условие продолжения, лишнего запроса каталога нет.",
    ),
    (
        "routine",
        "handoff",
        "Передай работу второму исполнителю и верни первому на другом шаге.",
        "Оба получили нужные сведения, первый не получил повторной подсказки.",
    ),
    (
        "documents",
        "questions",
        "Подготовь блок, запиши вопросы и повтори запрос после потери ответа.",
        "Нет дубликатов, сохранились номера.",
    ),
    (
        "documents",
        "move",
        "Перенеси запись после изменения исходника.",
        "Устаревший просмотр отвергнут, затем перенос с актуальной версией сохранил связи.",
    ),
    (
        "testing",
        "run",
        "Получи карточку, выполни разрешённый набор, восстанови состояние по идентификатору.",
        "Наблюдения относятся к правильной сборке. Нет второго запуска.",
    ),
    (
        "testing",
        "import",
        "Импортируй повторный отчёт CI и сверь результат.",
        "Дубликат не меняет зачёт и историю.",
    ),
    (
        "acceptance",
        "explain",
        "Объясни отказ при полностью выполненном плане.",
        "Названы оба отказа, их источники и ограничения.",
    ),
    (
        "acceptance",
        "recheck",
        "Перепроверь сборку после исправления и сохрани протокол.",
        "Старые свидетельства не выданы за новые. Запись не разрешила выпуск.",
    ),
)
VARIANTS = ("baseline", "candidate")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def count(row, key):
    value = row.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"{row.get('id', row.get('run'))}: invalid {key}")
    return value


def schedule(plan):
    conditions = plan["conditions"]
    required = ["model", "client", "loading", "rights", "inputs", "state", "context", "limits", "failures"]
    if not all(text(conditions.get(key)) for key in required):
        raise ValueError("Missing trial conditions")
    if plan["mode"] not in ("synthetic", "observed") or not text(plan["candidate"]):
        raise ValueError("Invalid trial mode or build")
    repeats = count(plan, "repeats")
    if not repeats:
        raise ValueError("Empty trial")
    trial = sha256(json.dumps([plan, TASKS], sort_keys=True).encode()).hexdigest()[:16]
    for repeat in range(1, repeats + 1):
        for index, (group, task, goal, expected) in enumerate(TASKS):
            order = VARIANTS if (repeat + index) % 2 else VARIANTS[::-1]
            for variant in order:
                yield {
                    "run": f"{trial}.{repeat}.{task}.{variant}",
                    "task": task,
                    "group": group,
                    "variant": variant,
                    "build": "dbc3cfc" if variant == "baseline" else plan["candidate"],
                    "mode": plan["mode"],
                    "conditions": conditions.copy(),
                    "goal": goal,
                    "expected": expected,
                }


class ClientLog:
    """Append before dispatch, then once at final usage, including failed attempts."""

    def __init__(self, stream):
        self.stream = stream

    def _append(self, event):
        self.stream.write(json.dumps(event) + "\n")
        self.stream.flush()

    def begin(self, run, role, phase, *, retry_of=None):
        attempt = uuid4().hex
        self._append(
            {"event": "begin", "id": attempt, "run": run, "role": role, "phase": phase, "retry_of": retry_of}
        )
        return attempt

    def finish(
        self, attempt, outcome, input_tokens, output_tokens, *, cached=None, reasoning=None, zero_proof=None
    ):
        self._append(
            {
                "event": "finish",
                "id": attempt,
                "outcome": outcome,
                "input": input_tokens,
                "output": output_tokens,
                "cached": cached,
                "reasoning": reasoning,
                "zero_proof": zero_proof,
            }
        )


def reconcile(client, dialogue):
    pending, finished, seen = {}, {}, set()
    for event in client:
        key = event["id"]
        if not text(key) or key in finished:
            raise ValueError(f"Invalid or duplicate client ID: {key}")
        if event["event"] == "begin" and key not in pending:
            previous = event.get("retry_of")
            if previous is not None and (
                previous not in finished or any(event[k] != finished[previous][k] for k in ("run", "role"))
            ):
                raise ValueError(f"{key}: unmatched retry")
            pending[key] = event
        elif event["event"] == "finish" and key in pending:
            start = pending.pop(key)
            finished[key] = {
                **event,
                "retry_of": start.get("retry_of"),
                **{k: start[k] for k in ("run", "role", "phase")},
            }
        else:
            raise ValueError(f"Unmatched client event: {key}")
    if pending:
        raise ValueError(f"Missing final usage: {sorted(pending)}")
    for row in dialogue:
        key = row["id"]
        if key in seen or key not in finished:
            raise ValueError(f"Duplicate or unknown dialogue ID: {key}")
        seen.add(key)
        attempt = finished[key]
        for field in ("run", "role", "phase", "outcome"):
            if not text(row[field]) or row[field] != attempt[field]:
                raise ValueError(f"{key}: unmatched {field}")
        if row.get("retry_of") != attempt.get("retry_of"):
            raise ValueError(f"{key}: retry mismatch")
        if row["role"] not in ("lead", "worker") or row["phase"] not in ("initial", "followup"):
            raise ValueError(f"{key}: invalid role or phase")
        for field, part in (("input", "cached"), ("output", "reasoning")):
            if count(row, field) != count(attempt, field):
                raise ValueError(f"{key}: unmatched {field}")
            for source in (row, attempt):
                if source.get("estimated") or (
                    source.get(part) is not None and count(source, part) > row[field]
                ):
                    raise ValueError(f"{key}: invalid usage")
        if not (row["input"] + row["output"]) and not text(attempt.get("zero_proof")):
            raise ValueError(f"{key}: unconfirmed zero")
    if missing := finished.keys() - seen:
        raise ValueError(f"Missing dialogue IDs: {sorted(missing)}")
    return finished.values()


def summarize(rows):
    totals = {variant: Counter() for variant in VARIANTS}
    for row in rows:
        totals[row["variant"]].update(row["usage"])
    totals["delta"] = totals["candidate"]["tokens"] - totals["baseline"]["tokens"]
    return totals


def report(plan, results, dialogue, client, operations_proof=""):
    runs = {}
    for trial, result in zip(schedule(plan), results, strict=True):
        key = trial["run"]
        if any(result.get(k) != v for k, v in trial.items()):
            raise ValueError(f"{key}: trial mismatch")
        if result.get("accepted") is not True or not text(result.get("evidence")):
            raise ValueError(f"{key}: unconfirmed result")
        usage = Counter(
            accepted=1,
            retries=0,
            tokens=0,
            other_tokens=0,
            calls=0,
            other_calls=0,
            initial=0,
            followup=0,
            input=0,
            output=0,
        )
        for field in ("mcp_calls", "interventions", "elapsed_ms"):
            usage[field] = count(result, field)
        runs[key] = dict(result, usage=usage, outcomes=Counter())
    for attempt in reconcile(client, dialogue):
        if attempt["run"] not in runs:
            raise ValueError(f"Unknown run: {attempt['run']}")
        run = runs[attempt["run"]]
        run["outcomes"][attempt["outcome"]] += 1
        usage = run["usage"]
        usage["retries"] += int(attempt["retry_of"] is not None)
        tokens = attempt["input"] + attempt["output"]
        if attempt["role"] == "lead":
            usage.update(calls=1, input=attempt["input"], output=attempt["output"], tokens=tokens)
            usage[attempt["phase"]] += tokens
        else:
            usage.update(other_calls=1, other_tokens=tokens)
    for key, run in runs.items():
        if not run["usage"]["calls"]:
            raise ValueError(f"{key}: missing lead telemetry")

    def breakdown(field):
        return {
            name: summarize(row for row in runs.values() if row[field] == name)
            for name in sorted({row[field] for row in runs.values()})
        }

    total = summarize(runs.values())
    before, after = total["baseline"], total["candidate"]
    lower = after["tokens"] * before["accepted"] < before["tokens"] * after["accepted"]
    return {
        "plan": plan,
        "runs": list(runs.values()),
        "tasks": breakdown("task"),
        "groups": breakdown("group"),
        "total": total,
        "lower": lower,
        "operations_proof": operations_proof,
        "verified": lower and plan["mode"] == "observed" and text(operations_proof),
    }
