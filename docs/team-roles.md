# Роли команды №4 в ЛР1

Тема проекта: прогнозирование стоимости жилья (Housing Price Prediction).
В команде три участника, поэтому пять ролей ЛР1 совмещаются. У каждого участника
своя issue и свой проверяемый артефакт в общей версии `lr1-v1`.

| Участник | GitHub | Роль в ЛР1 | Зона результата | Issue | Ветка для PR |
|---|---|---|---|---|---|
| Саргсян Айк | [@haiksarg](https://github.com/haiksarg) | Release lead, Repository administrator | План ЛР1 и issues, связи issue–PR, правила `main`, шаблоны issue и PR, tag `lr1-v1` | [#1](https://github.com/haiksarg/T26_MLOps/issues/1) | `chore/issue-1-repo-governance` |
| Ильин Андрей | [@icy07](https://github.com/icy07) | Environment engineer, Quality engineer | Версия Python, проверенные команды установки и запуска в README, чистая установка, CI (Ruff, pytest) | [#2](https://github.com/haiksarg/T26_MLOps/issues/2) | `adreyil` |
| Шереметов Мурат | [@Sheremgato](https://github.com/Sheremgato) | Documentation and risk reviewer | ADR 0001, CONTRIBUTING, CODEOWNERS, проверка рисков | [#3](https://github.com/haiksarg/T26_MLOps/issues/3) | `mourberg` |

## Как изменения попадают в `main`

1. Участник работает в своем форке репозитория `haiksarg/T26_MLOps` в ветке с понятным именем.
2. Pull request из форка в свою ветку (`adreyil` или `mourberg`) — review Release lead.
3. Pull request из своей ветки в `main` с `Closes #N` — review и merge Release lead.
4. Изменения Release lead проходят через pull request в `main` с review другого участника.

Правила `main` и исключения процесса: [docs/evidence/lr1-branch-rules.md](evidence/lr1-branch-rules.md).

# Роли команды №4 в ЛР2

Пять ролей ЛР2 совмещаются. Работа собирается в ветке `lab2/data-contract`
и попадает в `main` одним pull request.

| Участник | Роль в ЛР2 | Зона результата | Issue |
|---|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | Contract engineer, Repository and documentation reviewer | Образец и его происхождение, `data/contract.json`, политика Git для данных, README, итоговый PR, tag `lr2-v1` | [#13](https://github.com/haiksarg/T26_MLOps/issues/13) |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | Quality engineer | Валидатор, отрицательные тесты, проверка данных в CI | [#14](https://github.com/haiksarg/T26_MLOps/issues/14) |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | Data steward, Leakage reviewer | Карточка данных, стратегия разделения, `FEATURES` и тест против утечки | [#15](https://github.com/haiksarg/T26_MLOps/issues/15) |

Путь изменений участников: форк → своя ветка (`adreyil`, `mourberg`) — review Release lead →
`lab2/data-contract` → итоговый PR в `main` с review участника, который не является автором.

# Роли команды №4 в ЛР3

Пайплайн DVC: `validate` → `split` → `preprocess`. Работа собирается в ветке `lab3/dvc-pipeline`.
Каждый участник сдает **один PR** из своего форка: в нем и работа, и evidence card.

| Участник | Зона результата в ЛР3 | Issue |
|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | DVC, полный набор под DVC, `params.yaml`, стадия `validate`, CI, итоговый PR, tag `lr3-v1` | [#23](https://github.com/haiksarg/T26_MLOps/issues/23) |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | Стадия `split`: стратифицированное разделение train/test, тесты разделения | [#24](https://github.com/haiksarg/T26_MLOps/issues/24) |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | Стадия `preprocess`: предобработка, обученная только на train, отчет и тесты | [#25](https://github.com/haiksarg/T26_MLOps/issues/25) |

# Роли команды №4 в ЛР4

Трек 6 «Стоимость жилья»: baseline — медиана цены train, варианты — линейная регрессия и случайный лес,
по 5 seed на вариант (15 запусков MLflow). Работа собирается в ветке `lab4/experiments`.
Каждый участник сдает **один PR** из своего форка: в нем и работа, и evidence card.

| Участник | Зона результата в ЛР4 | Issue |
|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | `train.py`: обучение и журналирование в MLflow (теги версий, сигнатура, skops, `reports/run.json`), baseline, стадия `train`, зависимости, CI, итоговый PR, tag `lr4-v1` | [#31](https://github.com/haiksarg/T26_MLOps/issues/31) |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | ADR 0002 «основная метрика и baseline», варианты — линейная регрессия и случайный лес, доверенные типы skops | [#32](https://github.com/haiksarg/T26_MLOps/issues/32) |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | 15 запусков эксперимента, сравнение через `mlflow.search_runs`, таблица со средним и разбросом в README, вывод | [#33](https://github.com/haiksarg/T26_MLOps/issues/33) |

# Роли команды №4 в ЛР5

С ЛР5 в команде четверо. Работа собирается в ветке `lab5/testing-pipeline`.
Каждый участник сдает **один PR** из своего форка: в нем и работа, и evidence card.

| Участник | Роль в ЛР5 | Зона результата | Issue | Ветка для PR |
|---|---|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | Integration engineer, Quality reviewer | Слои тестов, `conftest.py`, bundle, smoke-тест, отчеты, tag `lr5-v1` | [#39](https://github.com/haiksarg/T26_MLOps/issues/39) | `lab5/testing-pipeline` |
| Комлев Кирилл ([@NGHtCONTROLA](https://github.com/NGHtCONTROLA)) | Data test engineer | Параметризованные тесты данных, проверка `row_shape` | [#40](https://github.com/haiksarg/T26_MLOps/issues/40) | `komlev` |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | Model test engineer | Тесты bundle и детерминированности | [#41](https://github.com/haiksarg/T26_MLOps/issues/41) | `adreyil` |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | Evaluation test engineer | Предусловия метрик, отказ при постоянной цели | [#42](https://github.com/haiksarg/T26_MLOps/issues/42) | `mourberg` |

# Роли команды №4 в ЛР6

Контейнеризация: образ `mlops-housing-price:lr6-<short-sha>`, Compose, отчеты inspect и smoke.
Работа собирается в ветке `lab6/containerization`. Каждый участник сдает **один PR** из своего форка:
в нем и работа, и evidence card. Роль каждого отличается от его роли в ЛР5.

| Участник | Роль в ЛР6 | Зона результата | Issue | Ветка для PR |
|---|---|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | Image engineer | HTTP API, многостадийный `Dockerfile`, базовый `compose.yaml`, отчет inspect, CI job `container`, tag `lr6-v1` | [#51](https://github.com/haiksarg/T26_MLOps/issues/51) | `lab6/containerization` |
| Комлев Кирилл ([@NGHtCONTROLA](https://github.com/NGHtCONTROLA)) | Model artifact engineer | Готовность `/readyz` по bundle, перенос модели в runtime | [#52](https://github.com/haiksarg/T26_MLOps/issues/52) | `komlev` |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | Runtime security engineer, Quality reviewer | Ограничения Compose, `.dockerignore`, таблица рисков | [#53](https://github.com/haiksarg/T26_MLOps/issues/53) | `adreyil` |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | Smoke-test engineer | `scripts/container_smoke.py`, отчет `lr6-smoke.json` | [#54](https://github.com/haiksarg/T26_MLOps/issues/54) | `mourberg` |

Review по кругу: @Sheremgato проверяет PR Кирилла, @NGHtCONTROLA — PR Андрея, @icy07 — PR Мурата и итоговый PR.

# Роли команды №4 в ЛР7

Контракт API версии 0.3.0: строгий request, типизированный response, единый `ErrorResponse`, OpenAPI-схема,
HTTP contract smoke. Работа собирается в ветке `lab7/api-contract`. Каждый участник сдает **один PR** из своего форка:
в нем и работа, и evidence card. Роль каждого отличается от его роли в ЛР6.

| Участник | Роль в ЛР7 | Зона результата | Issue | Ветка для PR |
|---|---|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | API contract engineer, интегратор | `PredictionRequest`, `PredictionResponse`, `ErrorResponse`, коды ответов, request ID, `/metrics`, contract tests, `docs/api.md`, tag `lr7-v1` | [#62](https://github.com/haiksarg/T26_MLOps/issues/62) | `lab7/api-contract` |
| Комлев Кирилл ([@NGHtCONTROLA](https://github.com/NGHtCONTROLA)) | OpenAPI engineer | `scripts/export_openapi.py`, `reports/openapi/lr7-openapi.json`, тесты схемы, проверка в CI | [#63](https://github.com/haiksarg/T26_MLOps/issues/63) | `komlev` |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | HTTP contract smoke engineer | `scripts/api_contract_smoke.py`, `reports/api/lr7-contract-smoke.json`, шаг в CI | [#64](https://github.com/haiksarg/T26_MLOps/issues/64) | `adreyil` |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | Model lifecycle engineer | Lifespan: 503 без модели, отказ запуска при поврежденной модели; тесты готовности | [#65](https://github.com/haiksarg/T26_MLOps/issues/65) | `mourberg` |

Review по кругу: @icy07 проверяет PR Кирилла, @Sheremgato — PR Андрея, @NGHtCONTROLA — PR Мурата и итоговый PR.

# Роли команды №4 в ЛР8

GitHub Actions как обязательный quality gate. Работа собирается в ветке `lab8/ci-quality-gates`.
Каждый участник сдает **один PR** из своего форка: работа, собственный красный run с исправлением и evidence card.

| Участник | Роль в ЛР8 | Зона результата | Issue | Ветка для PR |
|---|---|---|---|---|
| Саргсян Айк ([@haiksarg](https://github.com/haiksarg)) | Владелец quality job, branch rules и PR process | События, права, concurrency, порядок gates, smoke training, required checks, `docs/ci.md`, tag `lr8-v1` | [#74](https://github.com/haiksarg/T26_MLOps/issues/74) | `lab8/ci-quality-gates` |
| Комлев Кирилл ([@NGHtCONTROLA](https://github.com/NGHtCONTROLA)) | Владелец diagnostic artifacts | Artifact с JUnit, validation и OpenAPI, 14 дней | [#75](https://github.com/haiksarg/T26_MLOps/issues/75) | `komlev` |
| Ильин Андрей ([@icy07](https://github.com/icy07)) | Владелец container job | Тег образа по полному SHA, `needs: quality`, отчеты контейнера | [#76](https://github.com/haiksarg/T26_MLOps/issues/76) | `adreyil` |
| Шереметов Мурат ([@Sheremgato](https://github.com/Sheremgato)) | Reviewer CI/security contract | `tests/test_ci_contract.py` | [#77](https://github.com/haiksarg/T26_MLOps/issues/77) | `mourberg` |

Review по кругу: @NGHtCONTROLA проверяет PR Андрея, @icy07 — PR Мурата и итоговый PR, @Sheremgato — PR Кирилла.

# Роли команды №4 в ЛР9

| Участник | Работа | Индивидуальный отказ | Куда направить PR |
|---|---|---|---|
| Айк Саргсян | Train, параметры, flow и CI smoke | Путь bundle недоступен | `main` |
| Андрей Ильин | Подготовка данных, retry и повторяемость | Временный сбой preprocess | `adreyil` |
| Мурат | Evaluate, порог MAE и отрицательный отчёт | MAE выше порога 0 | `mourberg` |
| Кирилл Комлев | Validate, отчёт и тест остановки flow | Удалён обязательный столбец | `komlev` |

# Роли команды №4 в ЛР10

| Участник | Работа | Индивидуальный сценарий | Ветка для PR |
|---|---|---|---|
| Айк Саргсян | Регистрация, signature, exact/alias, CI smoke | Изменён bundle после Prefect run | `main` |
| Андрей Ильин | Gate, rejected report и сохранение champion | MAE выше порога 0 | `adreyil` |
| Мурат | Promotion, rollback и smoke восстановленной версии | Несуществующая цель rollback | `mourberg` |
| Кирилл Комлев | Version tags, manifest и проверка происхождения | Несовпадение reviewed version и candidate | `komlev` |
