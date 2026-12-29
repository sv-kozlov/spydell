"""Client-independent handoff. No subprocess, provider selection or dispatch."""

import json

from .agent_files import manifest, select
from .agents import decision
from .context import digest

ROLES = {
    "proposal": "Только чтение. Верни код без Markdown либо NEEDS_CONTEXT с обоснованием запроса. Терминал, правки, проверки и отметку оставь ведущему.",
    "implement": "Изменяй только порученные исходники после сверки допуска и полномочий. Отчитайся о проверках. Не утверждай собственное ревью.",
    "review": "Независимо сверь факты и требования. Приведи замечания и пробелы без правок. При участии в авторстве сообщи об этом.",
    "lead": "Сверь цели, ограничения и полномочия. Координируй исполнителей и проверку результата.",
}


def prepare(view, root, filename=None, role=None, *, legacy=False, session=None, recipient=None,
            planning=None, store=None):
    a = view.get("assignment")
    if (not view.get("complete") or view.get("issues") or not a
            or not view.get("version") or not (view.get("user_goal") or "").strip()):
        raise ValueError(f"Нужно полное поручение с действием и целью — {view.get('issues', [])}")
    if view.get("mode") != "full":
        raise ValueError("Повторите без --previous или с --restore-context")
    action = a["action"]
    if action == "implement" and view["cycle"]["step"] != "act":
        raise ValueError("Задача недоступна для реализации. Сверьте готовность через check context")
    role = role or {"implement": "proposal", "verify": "review"}.get(action, "lead")
    if (role not in ROLES or (role in ("proposal", "implement") and action != "implement")
            or (role == "review" and action != "verify")):
        raise ValueError("Роль не подходит к действию")
    purpose = "review" if role == "review" else "tasks"
    target = decision(root, purpose) if root else None
    if target and target["status"] == "current":
        raise ValueError("Выбрана текущая модель. Выполните поручение в текущей сессии")
    if target and target["status"] in ("unavailable", "invalid"):
        raise ValueError("Внешний исполнитель отключён или выбор повреждён. Используйте локальное поручение")
    hint = (f"Примени навыки Spydell ({', '.join(a['required_skills'])}) и профили "
            f"({', '.join(a['profiles'])}). Роль {role}. {ROLES[role]} "
            "Соблюдай assignment.loading_rule. Поручение само по себе не разрешает запись или внешние вызовы.")
    selected = target["selected"] if target else None
    # The caller and the client manifest can have distinct session namespaces.
    binding = (selected, recipient, session, role, legacy) if selected or recipient else None
    namespace = [str(root)]
    if (planning and planning != root) or store:
        namespace.extend([str(planning or root), store])
        if binding:
            binding = (binding, namespace)
    request = ""
    receipt = dict(required={}, reused={}, hashes={}, scope=None)
    if filename is not None or not legacy:
        data = manifest(filename) if filename is not None else {"files": []}
        files, request, receipt, sources = select(root, data, view, binding=binding)
        field = "pi_files" if legacy else "agent_files"
        view = dict(view, assignment=dict(a, sources=sources), **{field: files})
        hint += (f" Читай только из {field}.available (каталог → имена). "
                 "В provided уже есть полный файл (full) или строки [от, до] включительно. "
                 "Тексты reused уже в этой сессии. Не перечитывай их. "
                 "Запрашивай только недостающие строки. Если нужного пути нет, сообщи ведущему.")
    prompt = hint + "\n" + json.dumps(view, ensure_ascii=False, separators=(",", ":"))
    if request:
        prompt += "\n" + request
    # A refresh changes the delivery, not the unit of work. Reading scope is separate.
    task = (view.get("task") or {}).get("id")
    if task:
        receipt["task_id"] = digest([*namespace, view.get("change"), task, action])
        previous = data.get("previous", {}) if filename is not None else {}
        if previous.get("task_id") == receipt["task_id"] and previous.get("next") == "refresh":
            parent = previous.get("delivery_id")
            if not isinstance(parent, str) or not parent:
                raise ValueError("Для восстановления нужна квитанция прежней доставки")
            receipt["previous_id"] = parent
    receipt.update(role=role, version=view["version"], inline=a.get("delivery") == "inline")
    receipt["id"] = digest([receipt, prompt, binding])
    return dict(prompt=prompt, delivery=receipt, recipient=target, authorized=False)
