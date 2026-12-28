"""Generate isolated prompts locally. No provider, network or file writes."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def section(file, heading):
    text = (SKILLS / file).read_text(encoding="utf-8")
    before, found, rest = text.partition(f"\n{heading}\n")
    if not found or not before or f"\n{heading}\n" in rest:
        raise ValueError(f"Нет однозначного раздела {heading}")
    return rest.partition("\n## ")[0].strip()


def review(source, draft):
    if not all(isinstance(s, str) and s.strip() for s in (source, draft)):
        raise ValueError("Нужны задание и черновик")
    instruction = section("spydell-interviewer/SKILL.md", "## Check the presentation before sending")
    instruction += "\nВерни только окончательный текст для собеседника. Если правок нет, повтори исходный текст."
    return [
        {"role": "system", "content": instruction},
        {"role": "user", "content": json.dumps({"задание": source, "черновик": draft}, ensure_ascii=False)},
    ]


def planning(source):
    rules = section("spydell-interviewer/SKILL.md", "## How many questions to present")
    contract = section("spydell/references/dialogue.md", "## Size and numbering")
    system = ("Подготовь только входной JSON объекта plan для question_plan. "
              "Сам расчёт и выдачу результата выполнит утилита. Без Markdown.\n"
              + rules + "\n" + contract)
    return [{"role": "system", "content": system}, {"role": "user", "content": source}]


def tool_prompt(source):
    files = ("spydell-grilling/SKILL.md", "spydell-interviewer/SKILL.md", "spydell/references/dialogue.md")
    system = ("Веди интервью по инструкциям ниже. Для расчёта доступна утилита Spydell. "
              "Карта, история и документы проекта недоступны.\n"
              + "\n".join((SKILLS / name).read_text(encoding="utf-8") for name in files))
    return [{"role": "system", "content": system}, {"role": "user", "content": source}]


def cases():
    data = json.loads(Path(__file__).with_name("interview-display.json").read_text(encoding="utf-8"))
    for item in data["planning"]:
        yield {"case": item["id"], "variant": "plan", "messages": planning(item["prompt"])}
        yield {"case": item["id"], "variant": "tool", "messages": tool_prompt(item["prompt"])}
    for item in data["review"]:
        for variant in ("valid", "flawed"):
            yield {"case": item["id"], "variant": variant,
                   "messages": review(item["prompt"], item[variant])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("plan", "tool", "valid", "flawed"))
    args = parser.parse_args()
    for case in cases():
        if not args.variant or case["variant"] == args.variant:
            print(json.dumps(case, ensure_ascii=False))
