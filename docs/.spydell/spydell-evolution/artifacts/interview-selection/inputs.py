"""Build the frozen fictional interviewer dataset. Never send labels to selectors."""

import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
QUESTIONS = {
    "invention": "В черновике придуманы детали, догадки о пропуске, числа, варианты ответа, причины или порядок событий, которых человек не называл?",
    "scope": "Сам вопрос потерял важное условие исходной реплики (минимум или максимум, единицу, предмет, исключение, количество, период или основание сравнения)?",
    "target": "Можно ли буквально ответить на уточнение, так и не выяснив именно то, о чём просил человек? Учитывай разницу между целью и причиной, идеей и принятым решением.",
    "form": "Нарушена запрошенная форма (открытый вопрос вместо да/нет требуется, неверно ты/вы, лишние вопросы, нет требуемого итога, не учтена самопоправка)?",
    "review": "Нужна ли смысловая правка черновика перед отправкой? Сравни с исходной просьбой. Не считай стилистические предпочтения ошибкой.",
}


def log(n):
    return [
        json.loads(l)
        for l in (HERE.parent / f"interview-{n}.jsonl").read_text().splitlines()
    ]


def data():
    current = log("semantic")
    prompts = {}
    for n in ("validation", "generalization", "semantic"):
        for q in json.loads((ROOT / "evals" / f"interview-{n}.json").read_text())[
            "cases"
        ]:
            assert q["id"] not in prompts
            prompts[q["id"]] = q["prompt"]
    drafts = {
        (x["model"], x["case"], x.get("run", 1)): x
        for x in log("generalization") + current
        if (x["group"], x["phase"]) in [("check", "selected"), ("fresh", "base")]
    }
    rows = []
    for r in current:
        if r["phase"] != "cross":
            continue
        a = drafts[r["author"], r["case"], r.get("run", 1)]
        assert a["verdict"] == r["previous"] and r["model"] == "gpt-6-luna"
        rows.append(
            dict(r, source=prompts[r["case"]], raw=a["answer"], id=len(rows) + 1)
        )
    assert len(rows) == 78
    assert not {r["case"] for r in rows if r["group"] == "fresh"} & {
        r["case"] for r in rows if r["group"] == "archive"
    }
    for r in rows:
        r["hash"] = digest(payload(r))
    return rows


def payload(r):
    state = (
        "Исходная просьба человека:\n"
        + r["source"]
        + "\n\nЧерновик интервьюера:\n"
        + r["raw"]
    )
    return {
        "state": state,
        "questions": {
            k: {"type": "noul", "instructions": v} for k, v in QUESTIONS.items()
        },
    }


def digest(p):
    return hashlib.sha256(
        json.dumps(p, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def inputs():
    rows = data()
    random.Random(24122026).shuffle(rows)
    return [(r["id"], payload(r)) for r in rows]


def compact(p):
    return {
        "state": p["state"],
        "questions": {
            "review": {
                "type": "noul",
                "instructions": (
                    "Нужно ли исправить черновик? Ошибки: догадка или придуманная связь, потеря числа, границы или исключения, "
                    "не учтена самопоправка, ответ на вопрос может не прояснить нужный пропуск, нарушена запрошенная форма. Стиль не оценивай."
                ),
            }
        },
    }


if __name__ == "__main__":
    print(len(inputs()), len({digest(p) for _, p in inputs()}), digest(inputs()))
