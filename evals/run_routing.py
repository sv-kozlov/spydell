#!/usr/bin/env python3
"""Routing eval for Spydell skills through Pi or an OpenAI-compatible endpoint.

  python3 evals/run_routing.py --transport pi --model PROVIDER/FREE_MODEL
  python3 evals/run_routing.py --cases evals/routing-handoffs.json --min 1 --transport pi --model PROVIDER/FREE_MODEL
  Repeat the handoff run with --role-only to omit linked criteria.
  OPENROUTER_API_KEY=... python3 evals/run_routing.py [--model ID]... [--min 0.8] [--base-url URL]

The model sees every Spydell skill description, the competitor descriptions from routing.json and the project rules
(the AGENTS.md block), then names the one skill for each request or "none". Prints a JSON report; exit code 1 when
accuracy is below --min, 2 when any case has no model response. Several --model values are tried in order on errors (free models
are rate-limited). Stdlib only.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODELS = ["google/gemma-4-31b-it:free", "nvidia/nemotron-3.5-lightning:free", "thinkingmachines/inkling:free"]


def descriptions(root=ROOT):
    """Return {skill name: description} from skills/*/SKILL.md front matter (plain or folded `>-`)."""
    found = {}
    for path in sorted(root.glob("skills/*/SKILL.md")):
        front = path.read_text(encoding="utf-8").split("---")[1]
        name = re.search(r"^name:\s*(\S+)", front, re.M).group(1)
        match = re.search(r"^description:\s*(>-?\s*\n((?:[ \t]+.*\n?)+)|(.+))", front, re.M)
        text = match.group(2) or match.group(3) if match else ""
        found[name] = " ".join(line.strip() for line in text.splitlines()).strip()
    return found


def prompt(skills, competitors, rules, request):
    listing = "\n".join(f"- {name}: {text}" for name, text in {**skills, **competitors}.items())
    return (f"Доступные навыки и их точные имена:\n{listing}\n\n"
            f"Правила проекта (AGENTS.md) имеют приоритет:\n{rules}\n\n"
            "Выбери один навык по требуемому результату. Имя без суффикса тоже может обозначать отдельный навык. "
            "Если по правилам достаточно прямой правки, ответь none. "
            "Верни только имя из списка или none, без пояснений.\n\n"
            f"Request: {request}")


def handoff_prompt(role, request, *, role_only=False):
    """Simulate an active role with or without its linked decision criteria."""
    if role not in ("spydell", "spydell-verify"):
        raise ValueError("Unknown handoff role")
    text = (ROOT / "skills" / role / "SKILL.md").read_text(encoding="utf-8")
    if not role_only and role == "spydell" and "(../spydell-retro/SKILL.md#when-to-run)" in text:
        retro = (ROOT / "skills/spydell-retro/SKILL.md").read_text(encoding="utf-8")
        start = retro.index("## When to run")
        text += "\n" + retro[start:retro.index("\n## ", start)]
    return (f"Вы действуете в роли {role}. Вот её инструкция.\n{text}\n\n"
            "Работа уже идёт. Выбери только один дополнительный навык из упомянутых в инструкции для следующего шага. "
            "Если такой шаг не нужен, ответь none. Верни только имя или none.\n" + request)


def parse(answer, names):
    """Accept only one named choice, optionally wrapped or prefixed with Skill:."""
    text = answer.strip().strip("`*\"' .").lower()
    text = re.sub(r"^skill:\s*", "", text).strip().strip("`*\"' .")
    for name in names:
        if text == name.lower():
            return name
    return "none" if text == "none" else "?"


def ask(base_url, key, model, content, timeout=120):
    payload = {"model": model, "messages": [{"role": "user", "content": content}],
               "temperature": 0, "max_tokens": 1024}
    if base_url.rstrip("/") == "https://openrouter.ai/api/v1":
        # Some endpoints require reasoning. Only the final choice belongs in the score.
        payload["reasoning"] = {"exclude": True}
        if model in {"meta/muse-ember-1.1", "subquadratic/subq-savant-1.5"}:
            payload["reasoning"]["effort"] = "low"
        if model.endswith(":free"):
            payload["provider"] = {"max_price": {"prompt": 0, "completion": 0}}
    body = json.dumps(payload).encode()
    request = urllib.request.Request(f"{base_url}/chat/completions", data=body, method="POST",
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    choice = data["choices"][0]
    content = choice["message"].get("content")
    if choice.get("finish_reason") == "length" or not isinstance(content, str) or not content.strip():
        raise ValueError("empty or truncated response")
    return content


def ask_pi(executable, model, content, timeout=120):
    """Use a fresh noninteractive Pi session without tools or additional context."""
    # Disabling tools alone leaves Pi's coding role in the system prompt.
    command = [executable, "--model", model, "--no-session", "--no-extensions", "--no-mcp",
               "--no-skills", "--no-prompt-templates", "--no-context-files", "--no-approve",
               "--no-tools", "--system-prompt", "Выбирай навык по переданным правилам. Классифицируй запрос без его выполнения.",
               "--thinking", "medium", "-p", content]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise ValueError(f"Pi exited {result.returncode}: {result.stderr.strip()[:500]}")
    if not result.stdout.strip():
        raise ValueError("empty Pi response")
    return result.stdout


def group_results(cases, results):
    """Keep contrast groups diagnostic, without changing the suite threshold."""
    groups = {}
    for case, result in zip(cases, results, strict=True):
        if group := case.get("group"):
            groups.setdefault(group, []).append((case["prompt"].strip(), result))
    report = {}
    for name, pairs in groups.items():
        models = {r["model"] for _, r in pairs if r["model"]}
        distinct = len({prompt for prompt, _ in pairs}) >= 2
        report[name] = dict(total=len(pairs), answered=sum(bool(r["model"]) for _, r in pairs),
                            passed=distinct and len(models) == 1 and all(r["model"] and r["ok"] for _, r in pairs))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", action="append", help="model id; repeat for fallbacks")
    parser.add_argument("--transport", choices=("http", "pi"), default="http")
    parser.add_argument("--pi-bin", default="pi", help="Pi executable (default: pi from PATH)")
    parser.add_argument("--jobs", type=int, default=3, help="parallel Pi requests (default 3)")
    parser.add_argument("--timeout", type=int, default=120, help="seconds per request (default 120)")
    parser.add_argument("--min", type=float, default=0.8, help="minimum accuracy (default 0.8)")
    parser.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    parser.add_argument("--cases", type=Path, default=ROOT / "evals/routing.json")
    parser.add_argument("--role-only", action="store_true", help="omit linked criteria in handoff cases")
    args = parser.parse_args()
    key = os.environ.get("OPENROUTER_API_KEY")
    if args.jobs < 1 or args.timeout < 1:
        parser.error("--jobs and --timeout must be positive")
    if args.transport == "pi" and (not args.model or any(
        not re.fullmatch(r"[A-Za-z0-9._-]+/[^\s]+", model) for model in args.model
    )):
        parser.error("Pi requires an explicit --model PROVIDER/MODEL; select an available free model")
    if args.transport == "http" and not key:
        sys.exit("OPENROUTER_API_KEY is not set")
    spec = json.loads(args.cases.read_text(encoding="utf-8"))
    if args.role_only and any("handoff_from" not in case for case in spec["cases"]):
        parser.error("--role-only requires handoff cases")
    skills, competitors = descriptions(), spec["competitors"]
    rules = (ROOT / spec["project_rules"]).read_text(encoding="utf-8")
    names = [*skills, *competitors]
    models = args.model or DEFAULT_MODELS

    def evaluate(item):
        number, case = item
        content = (handoff_prompt(case["handoff_from"], case["prompt"], role_only=args.role_only)
                   if "handoff_from" in case
                   else prompt(skills, competitors, rules, case["prompt"]))
        got, used, error = "?", None, ""
        for model in models:
            try:
                answer = (ask_pi(args.pi_bin, model, content, args.timeout) if args.transport == "pi"
                          else ask(args.base_url, key, model, content, timeout=args.timeout))
                got, used = parse(answer, names), model
                break
            except (urllib.error.URLError, KeyError, IndexError, TimeoutError, ValueError,
                    OSError, subprocess.TimeoutExpired) as exc:
                detail = f"timeout after {args.timeout}s" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)
                error = f"{model}: {detail}"
                if isinstance(exc, urllib.error.HTTPError) and exc.code in (401,403):
                    sys.exit(f"Authorization failed (HTTP {exc.code})")
                if args.transport == "http":
                    time.sleep(2)
        print(number, used or error, got, file=sys.stderr, flush=True)
        return {"prompt": case["prompt"], "expect": case["expect"], "got": got, "model": used,
                "ok": got == case["expect"], **({"error": error} if used is None else {})}

    cases = list(enumerate(spec["cases"], 1))
    if not cases:
        sys.exit("Routing suite is empty")
    if args.transport == "pi":
        with ThreadPoolExecutor(max_workers=args.jobs) as executor:
            results = list(executor.map(evaluate, cases))
    else:
        results = [evaluate(case) for case in cases]
    answered = [item for item in results if item["model"]]
    accuracy = sum(item["ok"] for item in results) / len(results)
    print(json.dumps({"transport": args.transport, "requested_models": models,
                      "role_only": args.role_only,
                      "models_used": sorted({item["model"] for item in answered}),
                      "accuracy": round(accuracy, 3), "answered": len(answered), "total": len(results),
                      "groups": group_results(spec["cases"], results),
                      "misses": [item for item in results if not item["ok"]]}, ensure_ascii=False, indent=2))
    sys.exit(2 if len(answered) != len(results) else 0 if accuracy >= args.min else 1)


if __name__ == "__main__":
    main()
