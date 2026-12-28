"""Read-only QA sheets and role-limited assignments (strengthen-testing REQ5)."""

import json

from ..workspace import QA_EVIDENCE
from .plan import digest
from .schema import fields, items, refs, require, text


def _exploration(charter, check, steps):
    path = f"checks.{check}.parameters.exploration"
    fields(charter, path, "goal minutes actions failure_signs", texts="goal")
    require(
        type(charter["minutes"]) is int and charter["minutes"] > 0, path + ".minutes"
    )
    refs(charter["actions"], path + ".actions", steps)
    for i, sign in items(charter["failure_signs"], path + ".failure_signs"):
        text(sign, f"{path}.failure_signs[{i}]")
    return dict(
        charter,
        report=(
            "Разделите записи на «Факты» и «Гипотезы». Воспроизводимый сбой — кандидат для регрессии. "
            "Укажите шаги воспроизведения."
        ),
    )


def _assignment(state, row):
    card = state["cards"][row["case"]]
    catalog = state["catalog"]
    # Project only the fields needed for independent verification.
    item = {
        key: row[key]
        for key in ("check_id", "environment", "stage", "case", "case_revision")
    }
    for key in ("title", "role", "goal", "data", "steps", "stop"):
        if key in card:
            item[key] = card[key]
    item["conditions"] = catalog["environments"][row["environment"]]
    item["preconditions"] = [
        dict(id=name, **catalog["fixtures"][name]) for name in card["preconditions"]
    ]
    name = card["cleanup"]
    item["cleanup"] = dict(id=name, **catalog["cleanups"][name])
    item["unchecked"] = [step["id"] for step in card["steps"]]
    item["test_output"] = (
        "Из результатов прогона в Git идёт только отчёт. Для скриншотов, логов и выгрузок "
        f"используйте новую папку `{QA_EVIDENCE}<run>/`, если Git её игнорирует, "
        "или временную папку вне репозитория."
    )
    check = row["check_id"]
    parameters = state["plan"]["checks"][check].get("parameters", {})
    if "exploration" in parameters:
        item["exploration"] = _exploration(
            parameters["exploration"], check, item["unchecked"]
        )
    return item


def _sheet(item):
    lines = [
        f"# {item['check_id']} · {item['title']}",
        f"Карточка {item['case']} · {item['case_revision']}",
        f"Роль — {item['role']}. Цель — {item['goal']}",
        item["test_output"],
        f"Среда — {item['environment']} · {item['stage']}",
        " · ".join(
            f"{key}={value}" for key, value in sorted(item["conditions"].items())
        ),
    ]
    if "data" in item:
        lines.append(
            "Данные — " + json.dumps(item["data"], ensure_ascii=False, sort_keys=True)
        )
    for prep in item["preconditions"]:
        lines.append(
            f"Подготовка — {prep['id']} · {prep['setup']} · {prep['resource']}"
        )
    lines.append("**Остановка** — " + item["stop"])
    for i, step in enumerate(item["steps"], 1):
        lines.extend(
            [
                f"## {i}. {step['id']} · {step['action']}",
                "Наблюдать — " + step["observe"],
                "Ожидается — " + step["expect"],
                "Факт ___ · Доказательство ___ · Дефект ___",
            ]
        )
    if charter := item.get("exploration"):
        lines.extend(
            [
                f"## После инструкции — исследование до {charter['minutes']} мин",
                charter["goal"],
                "Разрешены только шаги " + ", ".join(charter["actions"]),
                "Признаки ошибки — " + " · ".join(charter["failure_signs"]),
                charter["report"],
            ]
        )
    cleanup = item["cleanup"]
    lines.append(
        f"**Очистка** — {cleanup['id']} · {cleanup['runner']} · {cleanup['resource']}"
    )
    return "\n\n".join(lines)


def _select(state, args, recipient):
    case, suite = args.get("case"), args.get("suite")
    require(bool(case) != bool(suite), "render", "choose a case or suite")
    suites = state["catalog"]["suites"]
    if suite:
        require(suite in suites, "suite", "unknown suite")
    rows = [
        row
        for row in state["obligations"]
        if row["case"]
        and (
            case in (row["check_id"], row["case"])
            if case
            else row["rule"] in suites[suite]
        )
    ]
    require(rows, "render", "no matching case")
    for row in rows:
        require(
            recipient in state["cards"][row["case"]]["allowed"],
            "recipient",
            "not allowed",
        )
    return rows


def render(state, args):
    """Return one whole-card page. A previous version acknowledges delivery only."""
    require(state["mode"] == "v2", "render", "plan v2 required")
    recipient = args.get("recipient", "human")
    require(recipient in ("human", "agent"), "recipient")
    rows = _select(state, args, recipient)
    limit = args.get("limit", len(rows))
    require(type(limit) is int and limit > 0, "limit")
    result = {k: state[k] for k in ("mode", "project", "change", "revision")}
    result.update(operation="render", recipient=recipient)
    # Bind an offset to the exact delivery, so CLI and MCP need no session store.
    session = args.get("session")
    require(session or limit >= len(rows), "session", "required for pagination")
    scope = digest([session, result, [row["fingerprint"] for row in rows]])
    previous = args.get("previous")
    start = 0
    if previous and not args.get("restore_context"):
        require(session, "previous", "session required")
        offset, _, signature = previous.partition(".")
        if (
            offset.isascii()
            and offset.isdigit()
            and len(offset) <= len(str(len(rows)))
            and int(offset) <= len(rows)
            and signature == digest([scope, int(offset)])
        ):
            start = int(offset)
    end = min(start + limit, len(rows))
    items = [_assignment(state, row) for row in rows[start:end]]
    result.update(version=f"{end}.{digest([scope, end])}", remaining=len(rows) - end)
    if recipient == "human":
        sheets = list(map(_sheet, items))
        if result["remaining"]:
            sheets.append(
                f"Осталось карточек — {result['remaining']}. Повторите запрос в той же сессии "
                f"с `--previous {result['version']}`."
            )
        result["markdown"] = "\n\n".join(sheets)
    else:
        result["cards"] = items
    return result
