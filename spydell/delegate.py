"""Audit host records, decide the next local step and account for every attempt."""

from collections import Counter

from .trial import check


def _usage(rows):
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        return None
    counts = Counter()
    for row in rows:
        for key in ("input", "output", "cacheRead", "cacheWrite"):
            amount = row.get(key, 0 if key == "cacheWrite" else None)
            if type(amount) is not int or amount < 0:
                return None
            counts[key] += amount
        total = sum(row.get(k, 0) for k in counts)
        if type(row.get("totalTokens", total)) is not int or row.get("totalTokens", total) != total:
            return None
    return dict(counts, totalTokens=sum(counts.values()), uncached=counts["input"] + counts["output"] + counts["cacheWrite"])


def audit(delivery, attempt, *, loaded=None, seen=None):
    """Treat the host event log as evidence, never the assistant's claim of reading."""
    if not delivery.get("id") or attempt.get("delivery_id") != delivery["id"]:
        raise ValueError("Квитанция относится к другому поручению")
    expected = delivery["required"]
    if loaded is None:
        loaded = delivery["reused"] | delivery.get("provided", {})
    if seen is None:
        seen = set(loaded)
    repeats, denied, mismatches = [], 0, []
    if not isinstance(attempt.get("reads"), list):
        raise ValueError("Нужен журнал чтений клиента")
    for event in attempt["reads"]:
        if not isinstance(event, dict) or not isinstance(event.get("path"), str):
            raise ValueError("Проверьте запись чтения")
        name = event["path"]
        if event.get("ok") is not True:
            denied += 1
            continue
        delivered = event.get("delivered")
        if (delivered is not True and (type(delivered) is not int or delivered < 1)) or event.get("full") is not True:
            continue
        if name in seen:
            repeats.append(name)
        seen.add(name)
        if name in expected:
            if event.get("sha256") != expected[name]:
                mismatches.append(name)
                loaded.pop(name, None)
            else:
                loaded[name] = expected[name]
    if attempt.get("compacted") or mismatches:
        loaded.clear()
    return dict(scope=delivery["scope"], loaded=loaded, missing=sorted(expected.keys() - loaded.keys()),
                repeats=repeats, denied=denied, mismatches=mismatches)


def decide(status, attempt, result, repeat):
    if status == "passed":
        return "accepted", ""
    if status in ("delivery_gap", "stale_source") and not repeat:
        return "refresh", "Восстанови полное поручение и проверь версии до повтора."
    if repeat:
        return "stop", "Передай ведущему повторную неудачу. Не отправляй задание снова."
    if status == "length":
        if not attempt.get("content", "").strip():
            return "split", "Выдели одну функцию с минимальным примером. Запроси только код."
        return "continue", "Сохрани завершённые функции. Запроси целиком только недостающие или оборванные функции."
    if status == "test_failed":
        failed = [v for v in result["tests"].values() if v["result"] != "pass"]
        if any(v["reason"] not in ("assertion", "source_error") for v in failed):
            return "inspect", "Ведущему проверить запуск тестов до повтора."
        return "repair", "Проверь " + ", ".join(dict.fromkeys(v["test"] for v in failed))
    if status == "baseline_mismatch":
        return "inspect", "Исходная проверка не подтвердила ожидания. Сверь пример и версию до правки."
    if status == "compatibility_change":
        change = result["compatibility"]
        return "inspect", f"Сверь изменение прежних значений в {change['function']} со строки {change['line']} исходника."
    if status == "needs_context":
        return "refresh", "Сверь доступ. Дополни поручение недостающим фрагментом с прежней квитанцией."
    if status in ("invalid_python", "wrong_scope"):
        return "repair", "Верни только полные разрешённые функции с прежними сигнатурами без Markdown."
    return "inspect", "Ведущему проверить результат и доступность проверок."


def _edits(record):
    flag = record.get("manual_edit", False)
    if type(flag) is not bool:
        raise ValueError("Для manual_edit укажите логическое значение")
    count = record.get("manual_edits", int(flag))
    if type(count) is not int or count < 0 or ("manual_edit" in record and bool(count) != flag):
        raise ValueError("Проверьте число ручных исправлений")
    return count


def evaluate(root, contract, record, execute=False):
    if (not isinstance(contract, dict) or not isinstance(record, dict)
            or not isinstance(contract.get("delivery"), dict)
            or not isinstance(record.get("attempts"), list) or not record["attempts"]):
        raise ValueError("Нужны контракт с delivery и журнал attempts")
    edits = _edits(record)
    attempts = record["attempts"]
    delivery = contract["delivery"]
    if (not isinstance(delivery.get("id"), str) or not isinstance(delivery.get("required"), dict)
            or not isinstance(delivery.get("hashes"), dict) or not isinstance(delivery.get("reused"), dict)
            or "scope" not in delivery or not delivery["reused"].items() <= delivery["required"].items()
            or not isinstance(delivery.get("provided", {}), dict)
            or not delivery.get("provided", {}).items() <= delivery["required"].items()
            or not delivery["required"].items() <= delivery["hashes"].items()
            or not (delivery["required"] or delivery.get("inline") is True)
            or ("trial" in contract and not isinstance(contract["trial"], dict))):
        raise ValueError("Неполный контракт передачи")
    if any(not isinstance(a, dict) or not isinstance(a.get("content", ""), str) for a in attempts):
        raise ValueError("Проверьте формат попыток")
    loaded = delivery["reused"] | delivery.get("provided", {})
    seen = set(loaded)
    repeats = denied = 0
    invalidated = False
    parent = delivery.get("previous_id")
    for attempt in attempts:
        event = audit(delivery, attempt, loaded=loaded, seen=seen)
        repeats += len(event["repeats"])
        denied += event["denied"]
        if invalidated:
            continue
        receipt = event
        if attempt.get("compacted") or event["mismatches"]:
            # Keep auditing costs and delivery IDs without reviving the invalid receipt.
            invalidated = True
            loaded = {}
    count = len(attempts) + int(bool(parent))
    result = {}
    if count > 2:
        status = "retry_limit"
    elif invalidated or receipt["missing"]:
        status = "delivery_gap"
    elif attempt.get("stop") not in ("stop", "length"):
        status = "interrupted"
    elif (delivery.get("role") == "proposal" and
          attempt.get("content", "").split(None, 1)[:1] == ["NEEDS_CONTEXT"]):
        status = "needs_context"
    elif "trial" not in contract:
        status = "length" if attempt["stop"] == "length" else "manual_review"
    else:
        if delivery.get("role") != "proposal":
            raise ValueError("Проверка кода доступна только для роли proposal")
        target = contract["trial"].get("path")
        expected = delivery["hashes"].get(target)
        if not expected or expected != contract["trial"].get("sha256"):
            raise ValueError("Нужен исходник этой передачи и его отпечаток")
        prior = attempts[0] if len(attempts) == 2 and attempts[0].get("stop") == "length" else {}
        result = check(root, contract["trial"], attempt.get("content", ""), execute,
                       delivery["hashes"], previous=prior.get("content", ""),
                       truncated=attempt["stop"] == "length")
        status = result["status"]
    action, feedback = decide(status, attempt, result, count >= 2)
    task_id = delivery.get("task_id", delivery["id"])
    receipt.update(task_id=task_id, delivery_id=delivery["id"], next=action)
    retry = None
    if action in ("repair", "split", "continue"):
        retry = dict(action=action, instruction=feedback, remaining_attempts=1,
                     failed_tests=[x for x in result.get("tests", {}).values() if x["result"] != "pass"])
        if status == "test_failed":
            retry["instruction"] = _repair_prompt(contract["trial"], retry["failed_tests"])
        if action == "continue" and "trial" in contract:
            retry["remaining"] = result["remaining"]
            feedback = retry["instruction"] = "Верни функции целиком без Markdown — " + ", ".join(result["remaining"])
        if action == "split" and "trial" in contract:
            retry["parts"] = contract["trial"].get("replace", [])
    return dict(id=delivery["id"], task_id=task_id, previous_id=parent,
                status=status, accepted=action == "accepted", next=action,
                feedback=feedback, retry=retry, receipt=receipt, checks=result, attempts=len(attempts),
                manual_edit=bool(edits), manual_edits=edits,
                repeats=repeats, denied=denied,
                usage=_usage([a.get("usage") for a in attempts]), authorized=False, model_called=False)


def _repair_prompt(trial, failures):
    """Keep the diagnostic table local. Include each distinct unmet condition once."""
    failures.sort(key=lambda row: row.get("baseline") != "pass")
    locations = {}
    for row in failures:
        kind = "Регрессия" if row.get("baseline") == "pass" else "Сбой"
        condition = row["condition"]
        where = row.get("at") or (row["test"] if row["test"] != condition else None)
        addresses = locations.setdefault((kind, condition), {})
        if where:
            addresses[where] = None
    issues = [f"{kind} «{condition}»" + (f" {', '.join(addresses)}" if addresses else "")
              for (kind, condition), addresses in locations.items()]
    names = ", ".join(trial["replace"])
    if trial.get("add"):
        names += " и нужные вспомогательные из " + ", ".join(trial["add"])
    return "\n".join([*issues, f"Верни только исправленные функции {names} целиком. "
                      "Начни с def. Без импортов, Markdown и пояснений."])


def summary(record):
    tasks = record.get("tasks") if isinstance(record, dict) else None
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("Нужны результаты tasks")
    deliveries = {}
    for task in tasks:
        if (not isinstance(task, dict) or not isinstance(task.get("id"), str)
                or not task["id"] or task["id"] in deliveries or type(task.get("accepted")) is not bool
                or task["accepted"] != (task.get("status") == "passed")
                or any(type(task.get(k)) is not int or task[k] < int(k == "attempts")
                       for k in ("attempts", "repeats", "denied"))):
            raise ValueError("Нужны уникальные итоговые отчёты поручений")
        deliveries[task["id"]] = task
    # At most one refresh. Count costs on both deliveries, acceptance only on the last.
    final = {}
    parents = set()
    gaps = []
    for task in tasks:
        key = task.get("task_id", task["id"])
        parent = task.get("previous_id")
        if not isinstance(key, str) or not key:
            raise ValueError("Нужен идентификатор задачи")
        if task["accepted"] and task["attempts"] + int(parent is not None) > 2:
            raise ValueError("Нельзя принять задачу после превышения лимита попыток")
        if parent is not None:
            if not isinstance(parent, str) or not parent or parent in parents or parent == task["id"]:
                raise ValueError("Повторная или неверная связь доставок")
            parents.add(parent)
            prior = deliveries.get(parent)
            if prior is None:
                gaps.append(parent)
            elif (prior.get("task_id") != key or prior.get("previous_id") is not None
                  or prior.get("next") != "refresh" or prior["accepted"] or prior["attempts"] != 1):
                raise ValueError("Доставки не образуют одну попытку восстановления")
    for task in tasks:
        if task["id"] in parents:
            continue
        key = task.get("task_id", task["id"])
        if key in final:
            raise ValueError("Повторный итог одной задачи")
        final[key] = task
    accepted = sum(t["accepted"] for t in final.values())
    recovered = {key for key, t in final.items()
                 if t["accepted"] and (t["attempts"] == 2 or t.get("previous_id"))}
    worker = _usage([t.get("usage") for t in tasks])
    leader = _usage(record.get("leader"))
    for usage in (worker, leader):
        if usage:
            usage["per_accepted"] = ({k: usage[k] / accepted for k in ("totalTokens", "uncached")}
                                     if accepted and not gaps else None)
    edits = [_edits(t) for t in tasks]
    edited = {t.get("task_id", t["id"]) for t, n in zip(tasks, edits) if n}
    automatic = sum(t["accepted"] and key not in edited for key, t in final.items())
    return dict(tasks=len(final), accepted=accepted, accepted_without_edits=automatic if not gaps else None,
                manual_edits=sum(edits), retries=sum(t["attempts"] for t in tasks) - len(final) if not gaps else None,
                accepted_after_retry=len(recovered) if not gaps else None,
                accepted_after_retry_without_edits=len(recovered - edited) if not gaps else None,
                automatic_share_of_accepted=automatic / accepted if accepted and not gaps else None,
                automatic_share_of_tasks=automatic / len(final) if not gaps else None,
                repeats=sum(t["repeats"] for t in tasks), denied=sum(t["denied"] for t in tasks),
                executor=worker, leader=leader, complete=bool(worker and leader and not gaps), missing_deliveries=gaps,
                authorized=False, model_called=False)
