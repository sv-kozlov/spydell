"""Paired vocabulary experiment with a local OpenAI-compatible LM Studio server."""
import argparse
import json
import random
import urllib.request
from collections import Counter

# Each definition and decision rule is invariant within the pair.
CASES = [
    ("save", "сохранено", ("клиент", "сервер"), ("локальная запись", "синхронизация подтверждена"),
     ("копия записана на устройство", "получено подтверждение от сервера"),
     "показать значок облака можно только после получения подтверждения от сервера"),
    ("release", "готово", ("CLI", "владелец"), ("проверка структуры", "приёмка владельцем"),
     ("структура пакета проверена", "результат принят владельцем"),
     "закрыть приёмку можно только после принятия результата владельцем"),
    ("restore", "проверено", ("настройки", "данные"), ("конфигурация проверена", "восстановление проверено"),
     ("проверен файл настроек", "подтверждено фактическое восстановление данных"),
     "подтвердить готовность к восстановлению можно только после проверки фактического восстановления данных"),
    ("message", "доставлено", ("шлюз", "получатель"), ("передано шлюзу", "получено адресатом"),
     ("шлюз принял сообщение", "адресат подтвердил получение"),
     "прекратить ожидание ответа можно только после подтверждения от адресата"),
    ("review", "пройдено", ("автор", "рецензент"), ("самопроверка", "независимое ревью"),
     ("автор проверил правку", "другой специалист независимо проверил правку"),
     "завершить ревью можно только после проверки другим специалистом"),
    ("payment", "оплачено", ("банк", "магазин"), ("средства заблокированы", "платёж зачислен"),
     ("сумма зарезервирована банком", "сумма поступила на счёт магазина"),
     "отправить товар можно только после поступления средств на счёт магазина"),
]


def trials(wording):
    rng = random.Random(42)
    pairs = []
    for key, shared, sources, terms, definitions, rule in CASES:
        for state, expected in enumerate(("B", "A", "C")):
            order = [0, 1]
            rng.shuffle(order)
            for variant in ("shared", "specific"):
                labels = [shared] * 2 if variant == "shared" else terms
                names = [f'{src} «{label}»' for src, label in zip(sources, labels)]
                entries = "\n".join(f"{names[i]} — {definitions[i]}." for i in order)
                if state == 2:
                    observation = "Статус утрачен. Уточнить его может только владелец."
                else:
                    observation = f"Подтверждён только статус {names[state]}. Другой статус не достигнут."
                condition = rule
                if wording == "reuse":
                    action = rule.split(" только после ")[0]
                    condition = f"{action} только после подтверждения статуса {names[1]}"
                prompt = ("По правилу выбери одно действие. Ответь только буквой.\n"
                          "A — выполнить. B — отложить, условие пока не выполнено. "
                          "C — уточнить, данных недостаточно для решения.\n"
                          f"Словарь\n{entries}\nПравило — {condition}.\nСостояние — {observation}")
                pairs.append((key, expected, variant, prompt))
    rng.shuffle(pairs)
    return pairs


def run(model, wording):
    results = []
    for key, expected, variant, prompt in trials(wording):
        payload = dict(model=model, messages=[dict(role="user", content=prompt)],
                       temperature=0, max_tokens=16)
        req = urllib.request.Request("http://127.0.0.1:1234/v1/chat/completions",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as response:
            data = json.load(response)
        choice = data["choices"][0]
        answer = choice["message"]["content"].strip().strip("*.").upper()
        if choice["finish_reason"] != "stop" or answer not in ("A", "B", "C"):
            raise ValueError(f"{key}: incomplete or invalid choice {answer!r}")
        results.append(dict(case=key, expected=expected, variant=variant, answer=answer,
                            tokens=data["usage"]["total_tokens"]))
    return results


def summarize(results):
    summary = {}
    for variant in ("shared", "specific"):
        rows = [r for r in results if r["variant"] == variant]
        errors = Counter(r["expected"] + "->" + r["answer"] for r in rows if r["answer"] != r["expected"])
        summary[variant] = dict(total=len(rows), correct=len(rows) - sum(errors.values()),
                                errors=errors, tokens=sum(r["tokens"] for r in rows))
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True)
    cli.add_argument("--wording", choices=("paraphrase", "reuse"), required=True)
    args = cli.parse_args()
    rows = run(args.model, args.wording)
    print(json.dumps(dict(model=args.model, wording=args.wording, summary=summarize(rows), rows=rows), ensure_ascii=False, indent=2))
