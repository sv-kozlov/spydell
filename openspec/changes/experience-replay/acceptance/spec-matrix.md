# Проверки L4a

| Возможность | Требование | Сценарий | Где реализовано | Тест | Задачи |
|---|---|---|---|---|---|
| specs/experience-replay/spec.md | Разделять наблюдения и сравнения по исходному плану | Старая серия | spydell/experience/replay.py | test_no_plan | 1.1 |
| specs/experience-replay/spec.md | Сопоставлять стороны по случаю и плану | Перекрёстные пропуски | spydell/experience/replay.py | test_crossed | 1.2 |
| specs/experience-replay/spec.md | Проверять состав вызовов и полноту исполнения | Подмена вызова | spydell/experience/replay.py | test_substitution | 1.3 |
| specs/experience-replay/spec.md | Воспроизводить критерий исходной методики | Разные правила | spydell/experience/replay.py | test_policies | 1.4 |
