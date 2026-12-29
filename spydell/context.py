"""Source-addressed context. A version is a cache key, never permission."""

import hashlib
import json
import re
from collections import OrderedDict, defaultdict

VERSION = re.compile(r"\bv\d+(?:\.\d+)*\b", re.IGNORECASE)
AUTO_PAGE_CHARS = 12_000


def _revoked(text):
    """Report affirmative status only. Keep the source text for ambiguous cases."""
    # A trailing condition qualifies the status even after a comma.
    for clause in re.split(r"[.;\n]|,(?![ \t]*(?:если|if)\b)|\b(?:но|but)\b", text.casefold()):
        status = re.search(r"\b(?:отозван[аоы]?|отмен[её]н[аоы]?|revoked)\b", clause)
        if not status or "?" in clause or re.search(r"\b(?:если|if)\b", clause):
            continue
        # A negated consequence after "and" does not negate the status.
        following = re.search(r"\b(?:и|and)\b", clause[status.end():])
        if following:
            clause = clause[:status.end() + following.start()]
        if not re.search(
            r"\b(?:не|нет|может|могут|будет|будут|not|never|no|may|might|could|will|would)\b"
            r"|n['’]t\b",
            clause,
        ):
            return True
    return False


def classify(hit):
    kind = hit["kind"]
    text = hit["text"]
    if kind == "history":
        return "history"
    if kind == "data":
        return "other"
    if kind in {"code", "test"}:
        return "implementation"
    if re.search(
        r"черновик|предлага\w+|draft|предложен\w*|не согласован\w*", text, re.IGNORECASE
    ):
        return "draft"
    if kind in {"spec", "rule", "contract"}:
        return "rule"
    # Free text is only a hint. A negated or mixed-status clause is ambiguous;
    # leave it for the agent instead of promoting it to an established fact.
    status = (r"проверен[а-яё]*|подтвержд[её]н[а-яё]*|измерен[а-яё]*|verified|observed|"
              r"согласован[а-яё]*|утвержд[её]н[а-яё]*|принят[а-яё]*|approved")
    for clause in re.split(r"[.;\n]", text):
        if re.search(rf"\b(?:{status})\b", clause, re.IGNORECASE) and re.search(
            r"\b(?:не|нет|без|not|never|no)\b", clause, re.IGNORECASE
        ):
            return "draft" if kind == "change" else "other"
    if re.search(
        r"\b(проверено|подтверждено|измерено|verified|observed)\b",
        text,
        re.IGNORECASE,
    ):
        return "observed"
    if re.search(
        r"\b(согласовано?|утверждено?|принято?|approved)\b", text, re.IGNORECASE
    ):
        return "rule" if kind == "decision" else "goal"
    return "draft" if kind == "change" else "other"


def assertion(hit):
    text = hit["text"].strip().rstrip(".")
    if hit.get("element") == "field" and hit.get("type"):
        return hit["name"], hit["type"]
    # One explicit scalar per statement. Unstructured assertions remain for the agent.
    clause = re.split(r"[.;]\s+|\n", text)[-1]
    field = re.fullmatch(r"([\w -]{1,80})\s*[:=]\s*([^|;\n]{1,120})", clause)
    if field:
        return field[1].strip().casefold(), field[2].strip()
    return None


def source_rule(rows):
    """Only explicit version-scoped declarations in project rules select a source."""
    rules = {}
    for hit, role, ref in rows:
        if hit["kind"] != "rule":
            continue
        for match in re.finditer(
            r"(?im)^(?:[-*]\s*)?(?:источник API|API source)\s+([\w.]+):\s*\x60?([^\x60\n ]+)\x60?\s*$",
            hit["text"],
        ):
            rules.setdefault(match[1].lower(), {})[match[2]] = ref
    return rules


def compare(hits, version=None):
    report = {
        k: []
        for k in (
            "rule",
            "goal",
            "observed",
            "draft",
            "implementation",
            "superseded",
            "conflicts",
            "deviations",
            "priority",
            "differences",
        )
    }
    scoped = []
    for hit in hits:
        role = classify(hit)
        if role not in report:
            continue
        versions = (
            {hit["version"].lower()}
            if hit.get("version")
            else {v.lower() for v in VERSION.findall(hit["text"])}
        )
        if version and versions and version.lower() not in versions:
            continue
        ref = {"path": hit["path"], "line": hit["line"], "versions": sorted(versions)}
        scoped.append((hit, role, ref))
    rules = source_rule(scoped)
    for h, role, ref in scoped:
        if h["kind"] != "contract" or not h.get("type"):
            continue
        candidates = rules.get(h.get("version", "").lower(), {})
        if len(candidates) != 1:
            continue
        primary, basis = next(iter(candidates.items()))
        matches = [
            (other, where)
            for other, _, where in scoped
            if other["path"] == primary
            and other.get("name") == h["name"]
            and other.get("version") == h["version"]
            and other.get("type")
        ]
        if len(matches) == 1 and h["path"] != primary:
            original, where = matches[0]
            report["priority"].append(
                {"field": h["name"], "source": where, "basis": basis}
            )
            if original["type"] != h["type"]:
                report["differences"].append(
                    {
                        "source": where,
                        "copy": ref,
                        "expected": original["type"],
                        "actual": h["type"],
                    }
                )
    replaced = {}
    for hit, role, ref in scoped:
        token = re.search(
            r"(?:заменяет|replaces)\s+\x60?(R\d+_Q\d+)\b", hit["text"], re.IGNORECASE
        )
        if (
            role != "rule"
            or not token
            or not version
            or len(ref["versions"]) != 1
            or re.search(r"не заменяет|не заменено", hit["text"], re.IGNORECASE)
        ):
            continue
        matches = [
            old
            for old, r, _ in scoped
            if r == "rule"
            and old is not hit
            and old["path"] == hit["path"]
            and (ids := re.findall(r"\bR\d+_Q\d+\b", old["text"]))
            and ids[0] == token[1]
            and assertion(old)
            and assertion(hit)
            and assertion(old)[0] == assertion(hit)[0]
        ]
        if len(matches) == 1:
            replaced[id(matches[0])] = ref
    fields = defaultdict(lambda: defaultdict(list))
    for hit, role, ref in scoped:
        if id(hit) in replaced:
            report["superseded"].append(dict(ref, by=replaced[id(hit)]))
            continue
        report[role].append(ref)
        pair = assertion(hit)
        if pair:
            key, value = pair
            fields[key][role].append((value, ref))
    for field, sets in fields.items():
        rules = sets["rule"]
        if len({v for v, _ in rules}) > 1 and not any(
            p["field"] == field for p in report["priority"]
        ):
            report["conflicts"].append(
                {"field": field, "sources": [r for _, r in rules]}
            )
        elif rules:
            expected, source = rules[0]
            for actual, where in sets["observed"]:
                if expected != actual and (
                    version or where["versions"] == source["versions"]
                ):
                    report["deviations"].append(
                        {
                            "field": field,
                            "expected": expected,
                            "actual": actual,
                            "sources": [source, where],
                        }
                    )
    return report


def digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


class Answers:
    def __init__(self):
        # Keep addresses and fingerprints, never previous source text or credentials.
        self.cache = OrderedDict()

    def render(
        self,
        key,
        hits,
        issues,
        *,
        budget=1800,
        limit=None,
        cursor=None,
        previous=None,
        full=False,
        auto_page=True,
    ):
        items = [(h["path"], h["line"], digest(h)) for h in hits]
        version = digest([key, items, issues, budget, full])
        prior = self.cache.get((key, previous)) if previous else None
        if prior is not None:
            self.cache.move_to_end((key, previous))
        result = {
            "version": version,
            "mode": "delta" if prior is not None else "full",
            "complete": not issues,
            "required_complete": False,
            "issues": list(issues),
            "hits": [],
            "unavailable": [],
        }
        revoked = [
            {"path": h["path"], "line": h["line"]}
            for h in hits
            if _revoked(h["text"])
        ]
        if revoked:
            result["revoked"] = revoked
        if prior is not None:
            present = {(p, line) for p, line, _ in items}
            result["unavailable"] = [
                {"path": p, "line": line}
                for p, line in sorted({(p, line) for p, line, _ in prior} - present)
            ]
            if result["unavailable"]:
                # Preserve missing addresses across a chain of deltas. A future
                # reappearance must be delivered even with the original text.
                version = digest([version, result["unavailable"]])
                result["version"] = version
                result["complete"] = False
                result["issues"].append(
                    "Сверить исчезнувшие адреса. Недоступность не означает отзыв."
                )
        selected = []
        remaining = budget * 3
        total_cost = 0
        known = {value for _, _, value in (prior or [])}
        for h in sorted(hits, key=lambda p: not p.get("required")):
            required = h.get("required", False)
            if not required and digest(h) in known:
                continue
            cost = len(h["text"]) + len(h["path"]) + 20
            total_cost += cost
            if selected and not required and not full and cost > remaining:
                result["omitted"] = result.get("omitted", 0) + 1
                continue
            remaining -= cost
            selected.append(h)
        if result.get("omitted"):
            result["budget_needed"] = (total_cost + 2) // 3
            result["complete"] = False
        if remaining < 0 and not full:
            result["over_budget"] = (
                "Ориентир бюджета превышен: обязательные фрагменты включены в выдачу. "
                "Для постраничной выдачи задайте limit и прочитайте все страницы."
            )
        if prior is not None:
            # The version also includes missing addresses, which persist as
            # placeholders in the cache but are absent from the current hits.
            result["unchanged"] = version == previous
        if auto_page and not full and limit is None and sum(len(h["text"]) for h in selected) > AUTO_PAGE_CHARS:
            limit = AUTO_PAGE_CHARS
            result["page_limit"] = limit
        token = digest([version, previous, limit, [digest(h) for h in selected]])
        offset = 0
        if cursor:
            prefix, _, raw = cursor.partition(":")
            if (
                prefix != digest([token, raw])
                or not limit
                or not raw.isdigit()
                or len(raw) > 18
                or int(raw) % limit
                or not 0 < int(raw) < sum(len(h["text"]) for h in selected)
            ):
                result.update(complete=False, restart=True)
                result["issues"].append(
                    "Изменилась редакция, получатель, область или последовательность. Начните заново."
                )
                return result
            offset = int(raw)
        if limit:
            start = offset
            space = limit
            for hit in selected:
                text = hit["text"]
                if start >= len(text):
                    start -= len(text)
                    continue
                if not space:
                    break
                fragment = text[start : start + space]
                page_hit = dict(hit, text=fragment, offset=start)
                if fragment != text:
                    page_hit.pop("decision", None)
                result["hits"].append(page_hit)
                space -= len(fragment)
                start = 0
            next_offset = offset + limit - space
            if next_offset < sum(len(h["text"]) for h in selected):
                result.update(
                    cursor=f"{digest([token, str(next_offset)])}:{next_offset}",
                    complete=False,
                )
                return result
        else:
            result["hits"] = selected
        result["required_complete"] = not result["issues"]
        if all(key) and (result["complete"] or (result["unavailable"] and not result.get("omitted"))):
            self.cache[key, version] = items + [
                (h["path"], h["line"], None) for h in result["unavailable"]
            ]
            self.cache.move_to_end((key, version))
            if len(self.cache) > 32:
                self.cache.popitem(last=False)
        return result
