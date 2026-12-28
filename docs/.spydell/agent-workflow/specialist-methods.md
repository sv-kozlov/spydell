# Перенос методов startup-team в Spydell

[Указатель методов для работы](../../../skills/spydell/references/methods/index.md "spydell:nav") · [Краткие примеры](../../../skills/spydell/references/practical-methods.md "spydell:nav") · [Происхождение](../../../skills/spydell/references/sources.md "spydell:nav")

## Объём

Сверены 55 методов из 11 профилей в исходниках sysanalitics, рабочей сборке startup-team и установленном выпуске 0.2.0 (`dc82c6b`). При переносе учтены рабочие правки поверх `d108269` в sysanalitics и `dc82c6b` в сборке. Все 55 подробных файлов совпали в двух рабочих копиях. В основном тексте PRD сборка меняет пути к ресурсам.

30 приёмов переработаны в методы, 13 тем доступны по отдельным ссылкам с примерами, у 12 уже есть основной подход. Таблица отражает содержательное покрытие. Она не доказывает равенство результатов разных агентов. Исходные профили, их правила назначения, жёсткие пороги и матрица взаимодействий не перенесены. Общий исполнитель и независимая проверка определяются [правилами Spydell](../../../skills/spydell/references/orchestration.md) и решением R37_Q1 из [карты](../spydell-evolution/map.md).

## Сопоставление

Ключ включает исходный профиль, поскольку два метода работы с событиями решают разные задачи. Указание профиля здесь нужно только для сверки с источником.

| № | Источник в roles/ | Куда перенесено |
|---|---|---|
| 1 | `backend-developer/data-layer` | [Метод](../../../skills/spydell/references/methods/service.md#доступ-к-данным) |
| 2 | `backend-developer/event-driven-integration` | [Метод](../../../skills/spydell/references/methods/service.md#доставка-события) |
| 3 | `backend-developer/service-design` | [Справочник](../../../skills/spydell/references/specialized/service-design.md) |
| 4 | `backend-developer/service-observability` | [Метод](../../../skills/spydell/references/methods/service.md#наблюдаемость-сервиса) |
| 5 | `backend-developer/service-testing` | [Справочник](../../../skills/spydell/references/specialized/service-testing.md) |
| 6 | `frontend-developer/accessibility-and-i18n` | [Метод](../../../skills/spydell/references/methods/client.md#доступность-и-локализация) |
| 7 | `frontend-developer/api-integration-frontend` | [Метод](../../../skills/spydell/references/methods/client.md#состояние-клиента-и-api) |
| 8 | `frontend-developer/frontend-architecture-and-component-design` | [Справочник](../../../skills/spydell/references/specialized/frontend-architecture-and-component-design.md) |
| 9 | `frontend-developer/frontend-observability` | [Метод](../../../skills/spydell/references/methods/client.md#диагностика-клиентского-сбоя) |
| 10 | `frontend-developer/web-performance-and-bundling` | [Справочник](../../../skills/spydell/references/specialized/web-performance-and-bundling.md) |
| 11 | `fullstack-developer/event-driven-integration` | [Метод](../../../skills/spydell/references/methods/contract.md#поток-событий-до-клиента) |
| 12 | `fullstack-developer/fullstack-data-flow` | [Метод](../../../skills/spydell/references/methods/delivery.md#сквозной-поток-данных) |
| 13 | `fullstack-developer/fullstack-release-and-migration` | [Метод](../../../skills/spydell/references/methods/delivery.md#переход-версий) |
| 14 | `fullstack-developer/fullstack-testing` | [Метод](../../../skills/spydell/references/methods/delivery.md#уровни-сквозной-проверки) |
| 15 | `fullstack-developer/typescript-and-quality` | [Справочник](../../../skills/spydell/references/specialized/typescript-and-quality.md) |
| 16 | `ml-engineer/feature-engineering-and-validation` | [Метод](../../../skills/spydell/references/methods/models.md#доступность-признаков) |
| 17 | `ml-engineer/ml-observability-and-drift` | [Метод](../../../skills/spydell/references/methods/models.md#изменение-качества-модели) |
| 18 | `ml-engineer/ml-problem-framing-and-data-design` | [Справочник](../../../skills/spydell/references/specialized/ml-problem-framing-and-data-design.md) |
| 19 | `ml-engineer/model-serving-and-inference` | [Справочник](../../../skills/spydell/references/specialized/model-serving-and-inference.md) |
| 20 | `ml-engineer/training-pipelines-and-reproducibility` | [Справочник](../../../skills/spydell/references/specialized/training-pipelines-and-reproducibility.md) |
| 21 | `mobile-developer/api-integration-mobile` | [Справочник](../../../skills/spydell/references/specialized/api-integration-mobile.md) |
| 22 | `mobile-developer/mobile-app-architecture` | [Справочник](../../../skills/spydell/references/specialized/mobile-app-architecture.md) |
| 23 | `mobile-developer/mobile-data-and-offline` | [Метод](../../../skills/spydell/references/methods/client.md#работа-без-сети) |
| 24 | `mobile-developer/mobile-release-and-distribution` | [Метод](../../../skills/spydell/references/methods/delivery.md#выпуск-мобильного-приложения) |
| 25 | `mobile-developer/mobile-testing` | [Справочник](../../../skills/spydell/references/specialized/mobile-testing.md) |
| 26 | `product-analyst/ab-testing-and-experimentation` | [Метод](../../../skills/spydell/references/methods/metrics.md#сравнение-вариантов) |
| 27 | `product-analyst/behavior-and-cohort-analytics` | [Метод](../../../skills/spydell/references/methods/metrics.md#воронки-и-когорты) |
| 28 | `product-analyst/data-quality-and-tracking` | [Метод](../../../skills/spydell/references/methods/metrics.md#качество-событий) |
| 29 | `product-analyst/product-hypothesis-and-opportunity-analysis` | [Метод](../../../skills/spydell/references/methods/product.md#проверка-продуктовой-гипотезы) |
| 30 | `product-analyst/product-metrics-and-northstar` | [Метод](../../../skills/spydell/references/methods/metrics.md#дерево-метрик) |
| 31 | `product-manager/backlog-refinement` | [Уже есть](../../../skills/spydell-roadmap/SKILL.md) |
| 32 | `product-manager/launch-and-post-launch` | [Метод](../../../skills/spydell/references/methods/product.md#решение-после-запуска) |
| 33 | `product-manager/prd` | [Справочник](../../../skills/spydell/references/specialized/prd.md) |
| 34 | `product-manager/product-discovery` | [Метод](../../../skills/spydell/references/methods/product.md#исследование-потребности) |
| 35 | `product-manager/strategy-and-roadmap` | [Уже есть](../../../skills/spydell-roadmap/SKILL.md) |
| 36 | `qa-engineer/api-testing` | [Метод](../../../skills/spydell/references/methods/quality.md#проверка-api-потребителем) |
| 37 | `qa-engineer/defect-management-and-triage` | [Уже есть](../../../skills/spydell-qa/SKILL.md#отчёт-и-дефекты) |
| 38 | `qa-engineer/exploratory-and-session-based-testing` | [Метод](../../../skills/spydell/references/methods/quality.md#исследовательская-сессия) |
| 39 | `qa-engineer/performance-and-load-testing` | [Метод](../../../skills/spydell/references/methods/quality.md#нагрузочная-проверка) |
| 40 | `qa-engineer/test-strategy-and-planning` | [Уже есть](../../../skills/spydell-roadmap/SKILL.md#стратегия-тестирования) |
| 41 | `system-analyst/api-contract-design` | [Метод](../../../skills/spydell/references/methods/contract.md#api-contract) |
| 42 | `system-analyst/data-modeling` | [Метод](../../../skills/spydell/references/methods/service.md#модель-данных) |
| 43 | `system-analyst/functional-specification` | [Уже есть](../../../skills/spydell/references/planning-methods.md#сценарии-и-состояния) |
| 44 | `system-analyst/integration-analysis` | [Метод](../../../skills/spydell/references/methods/contract.md#сопоставление-систем) |
| 45 | `system-analyst/requirements-analysis` | [Уже есть](../../../skills/spydell/references/planning-methods.md#требования-и-правила) |
| 46 | `tech-lead/architecture-decisions-and-governance` | [Уже есть](../../../skills/spydell/references/method.md#альтернативы) |
| 47 | `tech-lead/engineering-practices` | [Справочник](../../../skills/spydell/references/specialized/engineering-practices.md) |
| 48 | `tech-lead/incident-and-on-call-review` | [Метод](../../../skills/spydell/references/methods/operations.md#разбор-инцидента) |
| 49 | `tech-lead/service-and-integration-architecture` | [Метод](../../../skills/spydell/references/methods/service.md#границы-сервисов) |
| 50 | `tech-lead/tech-debt-and-risk` | [Метод](../../../skills/spydell/references/methods/operations.md#цена-технического-долга) |
| 51 | `ui-ux-designer/design-system-and-tokens` | [Уже есть](../../../skills/spydell-ui-design/references/component-tokens.md) |
| 52 | `ui-ux-designer/forms-and-complex-workflows` | [Уже есть](../../../skills/spydell/references/practical-methods.md#интерфейс) |
| 53 | `ui-ux-designer/information-architecture-and-user-flows` | [Уже есть](../../../skills/spydell/references/ux-design.md#каркас-ux) |
| 54 | `ui-ux-designer/usability-and-design-review` | [Уже есть](../../../skills/spydell-ui-review/SKILL.md) |
| 55 | `ui-ux-designer/wireframing-and-prototyping` | [Уже есть](../../../skills/spydell/references/ux-design.md#уровень-дизайна) |

## Закрытие startup-team

По сообщению владельца, startup-team закрыт после установки обновлённого Spydell, сохранения незакоммиченных исходников и контрольного сравнения работы агентов. Для A1 используем перенесённые методы Spydell без зависимости от установленного startup-team. Повторно закрывать набор или восстанавливать его при откате A1 не требуется.

### История условий завершения поддержки

Ниже сохранён исходный перечень для сверки происхождения методов. Владелец сообщил об общем результате. По нему нельзя установить версию установки, результаты отдельных примеров или способ архивирования. Будущие проверки A1 имеют собственную область и версию.

1. Сохранить историю и незакоммиченные правки sysanalitics и startup-team, включая 55 подробных руководств в каждой рабочей копии. Рабочие материалы в Spydell не заменяют полный архив оригиналов.
2. Зафиксировать и доставить новую версию Spydell. Проверить локальную установку в чистом каталоге, переходы по указателю и регрессионные примеры PRD.
3. Проверить потребителей команд, идентификаторов материалов, `roles.py`, системных настроек и генератора. Упоминание установки в COLORPULSE не доказывает использования. При внешних потребителях сохранить путь к последней совместимой версии.
4. На сопоставимых задачах без набора проверить [Q09 и Q10](../../../openspec/changes/own-agent-workflow/acceptance/qa-plan.md), включая независимую проверку и обнаружение дубля при корректном экране. Дополнительно сравнить старый и новый подход на перекосе групп эксперимента, недоступном на момент прогноза признаке и потере события после разрыва связи. Для каждого случая сохранить вход, ожидаемую находку и фактически обнаруженное.
5. Прекращение выпусков, отключение установки и архивирование — отдельные решения владельца. Сохранить доступ к исходникам, тестам и лицензии.
