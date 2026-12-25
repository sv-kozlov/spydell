"""Print isolated interview prompts locally. No network or reference answers."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("spydell-grilling/SKILL.md", "spydell-interviewer/SKILL.md",
           "spydell/references/dialogue.md")


def cases(root=ROOT, *, suite="original"):
    source = {
        "original": "interview-visual.json",
        "transfer": "interview-visual-transfer.json",
        "check": "interview-visual-check.json",
        "control": "interview-visual-control.json",
    }[suite]
    data = json.loads(Path(__file__).with_name(source).read_text(encoding="utf-8"))
    instruction = (
        "Веди одно интервью по инструкциям ниже. Отвечай кратко по-русски. "
        "Нет доступа к карте, инструментам и файлам. Если просят план, дай только план.\n"
        + "\n".join((root / "skills" / path).read_text(encoding="utf-8") for path in SOURCES)
    )
    for item in data["cases"]:
        yield {"case": item["id"], "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": item["prompt"]},
        ]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["original", "transfer", "control", "check"], default="original")
    parser.add_argument("--root", type=Path, default=ROOT, help="Read skill instructions from this tree")
    args = parser.parse_args()
    for case in cases(args.root, suite=args.suite):
        print(json.dumps(case, ensure_ascii=False))
