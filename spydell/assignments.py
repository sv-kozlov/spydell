"""Prepare a task assignment without granting permission or executing a skill."""

import hashlib
import re
from pathlib import Path

from .doctor import SKILLS
from .trace import CASE
from .task_metadata import graph_description

# A plan selects work. The existing "tasks" action authors task documents.
ACTIONS = {
    "explore": ("spydell", "Для каждого сценария отдели факт из наблюдения от ожидаемого поведения и пробела. Объясни последствия. Без правок."),
    "plan": ("spydell-plan", "Укажи первую задачу, её критерий и что она открывает по графу. Не объявляй дефект продукта блокировкой плана. Без запуска работ и правок."),
    "spec": ("spydell-spec", "Подготовь только порученный документ. Формулируй условия и ожидаемые исходы. Без реализации и утверждений о прогоне."),
    "implement": ("spydell-implement", "Сверь допуск и отдельное поручение. Измени только разрешённую часть и проверь результат."),
    "verify": ("spydell-verify", "Для каждого сценария приведи точное наблюдение из источника, затем вердикт. Не переноси факты между случаями. Непроверенные части назови явно. Без исправлений."),
}
PROFILES = {
    "user": "Проверь путь человека, состояния, прерывание и возврат по применимым источникам.",
    "system": "Сверь исходное состояние, эффект, отказ и восстановление, включая новые данные и связи.",
    "contract": "Сверь источник договора, версии сторон, совместимость и ошибки на примерах потребителей.",
}
SPECIALISTS = tuple(s for s in SKILLS if s not in {v[0] for v in ACTIONS.values()})
MATRIX = {
    (action, profile): (skill, boundary, criterion)
    for action, (skill, boundary) in ACTIONS.items()
    for profile, criterion in PROFILES.items()
}
PROFILE_LIST = {"type": "array", "minItems": 1, "items": {"type": "string", "enum": list(PROFILES)}}
TASK_FIELDS = {
    "profiles": PROFILE_LIST,
    "required_skills": {
        "type": "object", "additionalProperties": False,
        "properties": {a: {"type": "array", "minItems": 1,
                           "items": {"type": "string", "enum": list(SPECIALISTS)}} for a in ACTIONS},
    },
}


def _names(values, allowed, field):
    if not isinstance(values, list) or not values or any(
        not isinstance(v, str) or v not in allowed for v in values
    ):
        raise ValueError(f"Проверьте {field}. Допустимы {', '.join(allowed)}")
    return list(dict.fromkeys(values))


def task_fields(resource):
    """Serialize only validated, action-scoped markers in the checkbox itself."""
    result = []
    if "profiles" in resource:
        profiles = _names(resource["profiles"], PROFILES, "profiles")
        result.append(f"[profiles: {', '.join(profiles)}]")
    skills = resource.get("required_skills", {})
    if not isinstance(skills, dict) or skills.keys() - ACTIONS.keys():
        raise ValueError("Проверьте действия в required_skills")
    for action, names in skills.items():
        selected = _names(names, SPECIALISTS, "required_skills")
        result.append(f"[required-skills.{action}: {', '.join(selected)}]")
    return "".join(" " + item for item in result)


_MARKER = re.compile(r"\[(profiles|профили|required-skills|обязательные-навыки)\b", re.I)


def task_settings(text):
    text, errors = graph_description(text)
    if errors:
        raise ValueError("; ".join(errors))
    profiles, skills = [], {}
    for match in _MARKER.finditer(text):
        end = text.find("]", match.end())
        if end < 0:
            raise ValueError("Незакрытая метка профиля или навыка")
        key, _, raw = text[match.end():end].partition(":")
        values = [v.strip() for v in raw.split(",")]
        if match[1].lower() in ("profiles", "профили"):
            if key or profiles:
                raise ValueError("Требуется одна метка profiles")
            profiles = _names(values, PROFILES, "profiles")
        else:
            action = key.removeprefix(".")
            if key != "." + action or action not in ACTIONS or action in skills:
                raise ValueError("Проверьте метку required-skills и её действие")
            skills[action] = _names(values, SPECIALISTS, "required-skills")
    return profiles, skills


def instruction_paths(skills, profiles):
    """Keep delivery and receipt validation on the same list of shipped files."""
    files = {f"{s}/SKILL.md": f"assignment_skills/{s}.md" for s in skills}
    if {"spydell-spec", "spydell-spec-review", "spydell-implement", "spydell-verify"}.intersection(skills):
        files["spydell/references/engineering.md"] = "guides/engineering.md"
    if "spydell-interviewer/SKILL.md" in files:
        files["spydell-interviewer/references/card.md"] = "guides/interview-card.md"
    for profile in profiles:
        files[f"spydell/references/profiles-{profile}.md"] = f"guides/profiles-{profile}.md"
    return files


def instructions(skills, profiles):
    """Read only allowlisted files shipped with this module, never from project root."""
    package = Path(__file__).resolve().parent
    source = (package.parent / "pyproject.toml").is_file() and not (package / "guides").exists()
    root = package.parent / "skills" if source else package
    result = {}
    for name, installed in instruction_paths(skills, profiles).items():
        path = root / (name if source else installed)
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Недоступна инструкция {name}")
        content = path.read_text(encoding="utf-8")
        if not content.strip():
            raise ValueError(f"Пустая инструкция {name}")
        result[name] = content
    return result


def _review(profiles, rows, required, glossary):
    """Keep independent reviewers and optional external tools outside the author's load."""
    if "user" in profiles or any(CASE.fullmatch(k) for row in rows for k in row.get("checks", ())):
        required.append("spydell-qa")
    if glossary and (glossary.get("issues") or glossary.get("warnings")):
        required.append("spydell-glossary")
    independent = "contract" in profiles or "spydell-spec-review" in required
    return {
        "independent": ["spydell-spec-review"] if independent else [],
        "code_quality": ["ponytail-review", "code-review"],
    }


def prepare(action, requested, description, rows, include, *, glossary=None):
    task_profiles, specialists = task_settings(description)
    declared = set()
    for row in rows:
        label = row.get("profile", "")
        if label:
            declared.update(_names([v.strip() for v in label.split(",")], PROFILES, row["source"]))
        elif not requested and not task_profiles:
            raise ValueError(f"{row['source']} — укажите profiles в задаче или передайте --profile")
    if task_profiles and not declared.issubset(task_profiles):
        raise ValueError("Профили задачи расходятся с матрицей сценариев")
    declared.update(task_profiles)
    if requested is not None:
        explicit = _names(requested, PROFILES, "profiles")
        if not declared.issubset(explicit):
            raise ValueError("Явный выбор исключает обязательный профиль задачи или сценария")
        declared.update(explicit)
    if not declared or action not in ACTIONS:
        raise ValueError("Укажите действие и профиль поручения")
    profiles = [p for p in PROFILES if p in declared]
    skill, boundary, _ = MATRIX[action, profiles[0]]
    required = [skill, *specialists.get(action, [])]
    interview = ("spydell-grilling", "spydell-interviewer")
    if any(name in required for name in interview):
        required.extend(name for name in interview if name not in required)
    if action == "verify":
        review = _review(profiles, rows, required, glossary)
        required = list(dict.fromkeys(required))
    docs = instructions(required, profiles)
    result = dict(
        action=action, skill=skill, profiles=profiles, required_skills=required,
        loading_rule=(
            "Примени все тексты assignment.instructions, файлы не перечитывай."
            if include else
            "До работы прочитай по одному разу все недостающие тексты из assignment.sources "
            "по возможности одним вызовом. "
            "Используй уже полученный текст той же версии. Одного имени недостаточно. "
            "Только пути из assignment.sources отсчитывай от каталога навыков. "
            "Пути проекта считай от рабочей папки с учётом корня планирования. "
            "Если текст недоступен или версия расходится, запроси include_instructions=true."
        ),
        focus_rule=(
            "Сверь user_goal и criterion с project_goal и выбранной веткой scope_context. "
            "Не додумывай цели. Соблюдай ограничения всех уровней. При конфликте останови зависимый шаг. "
            "Сверь task.done и актуальные observations, не повторяй подтверждённую работу без причины."
        ),
        boundary=boundary, criteria={p: MATRIX[action, p][2] for p in profiles},
        sources={path: hashlib.sha256(text.encode()).hexdigest() for path, text in docs.items()},
        evidence_rule=(
            "Требования и rows задают ожидания, checks — только имена проверок. "
            "Для факта нужен результат конкретного прогона или наблюдение с источником. "
            "Для каждого эффекта без наблюдения укажи «не проверено». "
            "Не приписывай плану факты из других файлов."
        ),
        delivery="inline" if include else "references",
    )
    if action == "verify":
        result["review"] = review
    if include:
        result["instructions"] = docs
    return result
