"""Prepare the isolated reviewer input locally. No network calls or file writes."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/spydell-interviewer/SKILL.md"
SECTION = "## Смысловая проверка перед отправкой"


def prepare(source, draft):
    """Use only the review step and the two texts. Never forward test labels."""
    if not all(isinstance(s, str) and s.strip() for s in (source, draft)):
        raise ValueError("Нужны исходная реплика и черновик.")
    parts = SKILL.read_text(encoding="utf-8").split(f"\n{SECTION}\n")
    if len(parts) != 2:
        raise ValueError("Нужен один раздел смысловой проверки.")
    instruction = parts[1].partition("\n## ")[0].strip()
    if not instruction:
        raise ValueError("Раздел смысловой проверки пуст.")
    payload = {"исходная реплика": source, "черновик": draft}
    return [
        {"role": "system", "content": instruction + "\n"},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def cases():
    """Yield the controlled pairs as separate requests, with metadata outside messages."""
    home = Path(__file__).parent
    inputs = json.loads((home / "interview-semantic.json").read_text(encoding="utf-8"))
    pairs = json.loads((home / "interview-semantic-pairs.json").read_text(encoding="utf-8"))
    prompts = {c["id"]: c["prompt"] for c in inputs["cases"]}
    for pair in pairs["cases"]:
        key = pair["id"]
        for variant in ("valid", "flawed"):
            yield {"case": key, "variant": variant,
                   "messages": prepare(prompts[key], pair[variant])}


if __name__ == "__main__":
    for case in cases():
        print(json.dumps(case, ensure_ascii=False), file=sys.stdout)
