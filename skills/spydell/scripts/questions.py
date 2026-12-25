"""Build a dialogue preview from the current handoff. No files or counters stored."""

import json
import re
import sys
from collections import Counter
from itertools import accumulate, zip_longest

LIMIT = {"simple": 15, "medium": 7, "complex": 3}
PRESENTATION_LIMIT = {
    "text": max(LIMIT.values()), "shared": 5, "diagram": 2,
    "prototype": 1, "comparison": 1, "animation": 1, "voice": 1,
}


def _positive(value, field):
    if type(value) is not int or value < 1:
        raise ValueError(f"{field} должен быть целым числом от 1")
    return value


def _bounds(item):
    if type(item.get("break_before", False)) is not bool:
        raise ValueError("break_before должен быть логическим значением")
    form = item.get("presentation", "text")
    if not isinstance(form, str) or form not in PRESENTATION_LIMIT:
        raise ValueError("Неизвестный способ показа (presentation)")
    difficulty = item.get("difficulty")
    if not isinstance(difficulty, str) or difficulty not in LIMIT:
        raise ValueError("Неизвестная сложность (difficulty)")
    visual = item.get("visual_id")
    if form == "shared" or "visual_id" in item:
        if not isinstance(visual, str) or not visual.strip():
            raise ValueError("Укажите непустой visual_id общей опоры")
    cap = min(LIMIT[difficulty], PRESENTATION_LIMIT[form])
    return min(cap, _positive(item.get("limit", cap), "limit")), visual if form == "shared" else None, item.get("break_before", False)


def _sizes(bounds, visible_limit=None):
    """Minimize block count, then variance, then prefer larger earlier blocks."""
    ceiling = max(LIMIT.values()) if visible_limit is None else _positive(visible_limit, "visible_limit")
    n = len(bounds)
    best = [(0, 0, 0)] * (n + 1)
    for start in range(n - 1, -1, -1):
        cap = min(ceiling, max(LIMIT.values()))
        shared = None
        options = []
        for end in range(start, min(start + cap, n)):
            limit, visual, separate = bounds[end]
            if end > start and separate:
                break
            if visual is not None:
                if shared is not None and shared != visual:
                    break
                shared = visual
            cap = min(cap, limit)
            size = end - start + 1
            if size > cap:
                break
            count, squares, _ = best[end + 1]
            options.append((count + 1, squares + size * size, -size))
        best[start] = min(options)
    sizes = []
    pos = 0
    while pos < n:
        size = -best[pos][2]
        sizes.append(size)
        pos += size
    return sizes


def _sequence(items):
    """Ordered steps, unordered members within a step. Keep multiplicity."""
    if not isinstance(items, list):
        raise ValueError("Для сверки нужен список шагов")
    steps = []
    for item in items:
        step = [item] if isinstance(item, str) else item
        if not isinstance(step, list) or not step or any(
            not isinstance(key, str) or not key.strip() for key in step
        ):
            raise ValueError("Шаг — непустой ключ или список ключей")
        steps.append(sorted(step))
    return steps


def _compare(check):
    if not isinstance(check, dict) or set(check) != {"expected", "actual"}:
        raise ValueError("Для сверки нужны expected и actual")
    expected = _sequence(check["expected"])
    actual = _sequence(check["actual"])
    first = next((i for i, (a, b) in enumerate(zip_longest(expected, actual), 1) if a != b), None)
    a, b = (Counter(k for step in seq for k in step) for seq in (expected, actual))
    return {"matches": first is None, "first_difference": first,
            "missing": list((a - b).elements()), "extra": list((b - a).elements())}


def _luminance(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
        raise ValueError("Ожидается непрозрачный цвет sRGB #RRGGBB")
    rgb = (int(color[i:i+2], 16) / 255 for i in (1, 3, 5))
    linear = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb)
    return sum(weight * v for weight, v in zip((0.2126, 0.7152, 0.0722), linear))


def _contrast(pair):
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("Нужна пара цветов")
    low, high = sorted(map(_luminance, pair))
    return (high + 0.05) / (low + 0.05)


_REVIEW_PATTERNS = (
    ("attribution", re.compile(
        r"\b(?:[А-ЯЁ][а-яё-]{1,39}|жена|муж|мама|мастер|координатор)\s+"
        r"(?:сказал[аи]?|говорил[аи]?|сообщил[аи]?|отметил[аи]?|отмечает|"
        r"считает|думает|хочет|предполагает|опасается|боится|приводит)\b"
        r"|\b(?i:слова|мнение|опасение|довод)\s+[А-ЯЁ][а-яё-]{1,39}\b")),
    ("certainty", re.compile(
        r"\b(?:не\s+(?:утека\w*|утеч\w*|раскро\w*|потребу\w*|требу\w*|"
        r"понадоб\w*|займ\w*|созда[её]\w*|покида\w*|нужн\w*|против)|"
        r"недоступ\w*|гарантирован\w*|исключ(?:а|е|ё)\w*|невозможно|"
        r"никогда|риска\s+нет)\b", re.IGNORECASE)),
)


def _review(data):
    """Find lexical signals only; this does not verify meaning or authorship."""
    if not isinstance(data, dict) or set(data) != {"draft"}:
        raise ValueError("Для проверки нужен только draft")
    draft = data["draft"]
    if not isinstance(draft, str) or not draft.strip() or len(draft) > 20000:
        raise ValueError("draft должен содержать от 1 до 20000 символов")
    signals = [{"kind": kind, "start": match.start(), "end": match.end(), "text": match.group()}
               for kind, pattern in _REVIEW_PATTERNS for match in pattern.finditer(draft)]
    result = {"scope": "lexical_only", "signals": sorted(signals, key=lambda x: (x["start"], x["kind"]))[:50]}
    if len(signals) > 50:
        result["truncated"] = True
    return result


def plan(data):
    """Only supplied constraints and keys. No project history, files or IDs."""
    result = {}
    allowed = {"groups", "visible_limit", "limit", "presentation", "visual_id", "checks", "colors", "review"}
    if not isinstance(data, dict) or not data or set(data) - allowed:
        raise ValueError("Допустимы " + ", ".join(sorted(allowed)))
    limits = [_positive(data[k], k) for k in ("visible_limit", "limit") if k in data]
    common = {k: data[k] for k in ("presentation", "visual_id") if k in data}
    if (limits or common) and "groups" not in data:
        raise ValueError("Для ограничений и способа показа нужны groups")
    if "visual_id" in common and common.get("presentation") != "shared":
        raise ValueError("Общий visual_id требует общего presentation=shared")
    for field in ("groups", "checks", "colors"):
        if field in data and (not isinstance(data[field], list) or not data[field]):
            raise ValueError(f"Нужен непустой список {field}")
    if "groups" in data:
        bounds = []
        starts = []
        ignored = []
        for index, item in enumerate(data["groups"], 1):
            if not isinstance(item, dict) or set(item) - {
                "count", "difficulty", "presentation", "visual_id", "limit", "break_before"
            }:
                raise ValueError("Неизвестные параметры группы")
            for key, value in common.items():
                if key in item and item[key] != value:
                    raise ValueError(f"Группа {index} противоречит общему {key}. "
                                     "При разных условиях задайте свойство только в группах")
            item = {**common, **item}
            count = _positive(item.get("count", 1), "count")
            if count > 10000 - len(bounds):
                raise ValueError("Серия превышает 10000 решений")
            limit, visual, separate = _bounds(item)
            starts.append(len(bounds))
            if "visual_id" in item and visual is None:
                ignored.append(index)
            bounds.append((limit, visual, separate))
            bounds.extend([(limit, visual, False)] * (count - 1))
        result["sizes"] = _sizes(bounds, min(limits, default=None))
        # A change in the input groups need not start a new message.
        ends = set(accumulate(result["sizes"]))
        joined = [i for i, start in enumerate(starts, 1) if start and start not in ends]
        if joined:
            result["joined_before"] = joined
        if ignored:
            result["ignored_visual_id"] = ignored
        if not ("checks" in data or "colors" in data or "review" in data):
            result["answer"] = ", ".join(map(str, result["sizes"]))
    if "checks" in data:
        result["checks"] = [_compare(check) for check in data["checks"]]
    if "colors" in data:
        result["contrast"] = [_contrast(pair) for pair in data["colors"]]
    if "review" in data:
        result["review"] = _review(data["review"])
    return result


def preview(last, history, pending, replies=None, delegated=False, visible_limit=None):
    """Existing numbers refer to questions already shown, never task or QA IDs."""
    existing = {item["number"]: dict(item) for item in history}
    if len(existing) != len(history) or not all(0 < n <= last for n in existing):
        raise ValueError("Сверьте историю и последний выданный номер")
    for number, answer in (replies or {}).items():
        item = existing[int(number)]
        if item.get("status", "open") not in {"open", "deferred"}:
            raise ValueError("Пересмотр принятого решения требует нового основания")
        if answer.get("status") not in {
            "answered",
            "deferred",
            "withdrawn",
        } or not answer.get("text"):
            raise ValueError("Нужен ответ или причина")
        item.update(status=answer["status"], response=answer["text"])
    choices = list(existing.values())
    by_key = {item["key"]: item for item in choices}
    if len(by_key) != len(choices):
        raise ValueError("Уточните, какие номера относятся к одному решению")
    topic = []
    seen = set()
    for request in pending:
        if request.get("fact") or (
            delegated and request.get("reversible") and not request.get("risk")
        ):
            continue
        if not all(
            existing.get(n, {}).get("status") == "answered"
            for n in request.get("requires", [])
        ):
            continue
        key = request["key"]
        if key in by_key:
            item = by_key[key]
            if item.get("status", "open") not in {
                "open",
                "deferred",
            } or not request.get("resume"):
                continue
            # A resumed decision keeps its original identity and content. Its
            # current display constraints may differ from the historical ones.
            if any(k in request for k in ("presentation", "visual_id", "limit", "break_before")):
                item = dict(item)
                if request.get("presentation", item.get("presentation")) != item.get("presentation"):
                    item.pop("visual_id", None)
                item.update({k: request[k] for k in ("presentation", "visual_id", "limit", "break_before") if k in request})
        else:
            item = request
        if key in seen or (topic and item["topic"] != topic[0]["topic"]):
            continue
        seen.add(key)
        topic.append(item)

    sizes = _sizes([_bounds(item) for item in topic], visible_limit)
    shown = []
    first = sizes[0] if sizes else 0
    for item in topic[:first]:
        key = item["key"]
        if key not in by_key:
            last += 1
            item = dict(item, number=last, status="open")
            choices.append(item)
            by_key[key] = item
        shown.append(item)
    return {"last": last, "history": choices, "block": shown, "sizes": sizes}


def answer_text(result):
    """Only a successful sizes-only calculation has a complete display answer."""
    if "answer" not in result:
        raise ValueError("Для готового ответа нужен расчёт размеров без дополнительных проверок")
    return result["answer"]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answer", action="store_true", help="Print question block sizes only")
    args = parser.parse_args()
    request = json.load(sys.stdin)
    if isinstance(request, dict) and {"last", "history", "pending"} & request.keys():
        result = preview(**request)
    else:
        result = plan(request)
    if args.answer:
        try:
            print(answer_text(result))
        except ValueError as exc:
            parser.error(str(exc))
    else:
        print(json.dumps(result, ensure_ascii=False))
