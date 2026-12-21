# Проверки L1

| Возможность | Требование | Сценарий | Где реализовано | Тест | Задачи |
|---|---|---|---|---|---|
| specs/experience-observations/spec.md | Сверять состав расходов и не складывать пересекающиеся итоги | Чужой вызов | spydell/experience/observations.py | test_cost | 1.1 |
| specs/experience-observations/spec.md | Восстанавливать разрешённые источники без повторных действий | Остановка и повтор | spydell/experience/sync.py | test_resume | 1.2 |
| specs/experience-observations/spec.md | Различать область и происхождение отчёта | Две выборки | spydell/experience/observations.py | test_report | 1.3 |
| specs/experience-observations/spec.md | Измерять самостоятельность по четырём показателям | Ручной вход | spydell/experience/observations.py | test_autonomy | 1.4 |
