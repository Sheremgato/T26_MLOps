# Индивидуальная карточка ЛР9 — Шереметов Мурат

- **Студент, группа, команда, GitHub:** Шереметов Мурат Олегович, Т26УПМО-Т.МО41, команда №4, @Sheremgato.
- **ЛР9, версия и PR:** текущая версия тестов `2d1567410226bbe48352b234515c7ce318e9f433`; собственные Prefect runs выполнены на `1553bdbaac239e625ce9cbac70c824aa6a49ffc1`, производственный код стадий сохранён. Исходная база `bd9db10` и направление ветки `lr9-mourberg` → `haiksarg:mourberg`. Работа, доказательства и карточка находятся в [PR #90](https://github.com/haiksarg/T26_MLOps/pull/90).
- **Роль и отличие от ЛР8:** evaluate и quality gate по MAE. В ЛР8 проверял настройки CI; в ЛР9 проверяю test-метрики, порог качества, целостность bundle и фактический отказ task в Prefect.
- **Issue и критерий:** [#88](https://github.com/haiksarg/T26_MLOps/issues/88). MAE, RMSE и baseline считаются на test; постоянный baseline — медиана цели train. Равенство MAE порогу допускается. При превышении порога сначала сохраняется `04-evaluation.json` с `passed=false`, затем evaluate/flow завершаются Failed, итоговый summary отсутствует.
- **Личный артефакт:** [tests/orchestration/test_evaluate.py](../../tests/orchestration/test_evaluate.py), шесть новых тестов. Реализация `evaluate_stage` в общей базе уже соответствует этим правилам и сохранена. Доказательства моих запусков находятся в [lr9-mourberg](lr9-mourberg/).

## Проверки

- До изменений: **3 passed** в `tests/orchestration`.
- После изменений: **9** тестов `tests/orchestration` входят в полный прогон **433 passed**; Ruff lint/format и `pip check` пройдены. В полном наборе осталось одно прежнее предупреждение MLflow/SQLAlchemy.
- Python **3.12.10**, Prefect **3.9.7**, macOS arm64. Окружение установлено через `pip install -e ".[dev,orchestration]"`.
- **GitHub Actions:** [run 48878516830](https://github.com/haiksarg/T26_MLOps/actions/runs/48878516830) на текущем commit тестов `2d15674` завершился success: quality, pipeline и container прошли, включая Prefect flow smoke.

| Проверяемое решение | Новый тест |
|---|---|
| Четыре test-метрики и baseline из медианы train; split восстанавливается по seed обучения | `test_evaluate_uses_test_metrics_and_train_median` |
| Порог точно равен полному измеренному MAE | `test_evaluate_accepts_threshold_equal_to_measured_mae` |
| Ближайший меньший float-порог отклоняется, отрицательный отчёт сохраняется | `test_evaluate_preserves_report_below_measured_mae` |
| Подготовленный CSV изменён после preprocess, прежний SHA остался в отчёте | `test_evaluate_rejects_prepared_csv_changed_after_preprocess` |
| Bundle изменён после train, SHA в training-report остался прежним | `test_evaluate_rejects_bundle_changed_after_train` |
| SHA совпадает, но формат bundle не поддерживается | `test_evaluate_validates_bundle_format_even_with_matching_hash` |

Ожидаемые MAE/RMSE в тесте вычисляются через `sklearn.metrics`. Для проверки источника seed используется train seed 7 при `split.random_state=42`; медианы train/test и ошибки модели на train/test различаются. При отказах целостности evaluation-report не создаётся.

**Замечание к нашему PR:** [комментарий Андрея](https://github.com/haiksarg/T26_MLOps/pull/90#discussion_r4887953098) учтён тестом целостности prepared CSV. Лишняя пустая строка сохраняет корректность таблицы для pandas и меняет SHA. При отключённой проверке хеша новый тест падает с DID NOT RAISE, а прежние пять проходят. Мутация проверялась только в изолированной копии.

## Реальные Prefect runs

| Сценарий | Имя и flow run ID | Порог MAE | Результат |
|---|---|---:|---|
| Общий запуск до изменений, `lr9-mourberg-success-01` | `classy-deer`, `1ab7067e-556d-48f5-b602-c1305165dde0` | 100000 | Completed, exit 0, [baseline summary](lr9-mourberg/baseline-run-summary.json) |
| Индивидуальный отказ, `lr9-mourberg-gate-01` | `marvellous-worm`, `b2d2e886-cd4e-45cd-9cbf-20975c0592dd` | 0 | evaluate и flow Failed, exit 1, [отрицательный отчёт](lr9-mourberg/failed-evaluation.json), без `run-summary.json` |
| Восстановление, `lr9-mourberg-success-02` | `intrepid-warthog`, `218add81-8ba1-4895-93aa-f29a4bea0b70` | 100000 | Completed, exit 0, [успешный summary](lr9-mourberg/success-run-summary.json) |

- **Первая упавшая task:** `evaluate`, имя в логе `evaluate-ce0`. Перед ней validate, preprocess и train завершились Completed. Первая ошибка: `ValueError: MAE 53722.50 выше порога 0.0`.
- **Retry:** фактически **0** для evaluate: в полном логе один Finished Failed этой task, событий Retry/Retrying/AwaitingRetry для неё нет. Task и flow настроены с `retries=0`. [Краткая выдержка лога с UUID и кодом выхода](lr9-mourberg/failed-log.txt).
- **Восстановление:** после отказа выполнен новый flow с порогом 100000 в новом каталоге `success-02`. Исходный каталог отказа сохранён. Каждый запуск получает свой каталог и файл модели; повторное использование существующего каталога запрещено.
- **Привязка к коду:** индивидуальный отказ и восстановление выполнены на `1553bdbaac239e625ce9cbac70c824aa6a49ffc1` с `git_dirty=false`; перед запуском отдельно проверено пустое `git status --porcelain`. Все четыре стадии восстановления завершились Completed.

## Происхождение и метрики

Это smoke на публичном образце из **40 строк**: train **32**, test **8**. Настройки: `params.smoke.yaml`, random forest, `10` деревьев, max_depth `12`, seed `42`, test_size `0.2`.

- SHA256 исходного образца: `e11e3d0baa7263ed5e5407f5f3ad5c398b07c49d739bc816953fa958bee146f0`.
- SHA256 подготовленного CSV: `5dfc5f190ad7d0ab97854c81a2a63687edd5e7e94304a4b8b6b61e56b7b78007`.
- Модель успешного запуска: `reports/prefect/lr9-mourberg-success-02/model.joblib`.
- SHA256 модели: `dff0be26ab7bce9759e7857689d51d80371291d7ba054a17212750f1c2069d8b`.
- Test MAE: **53722.5**; RMSE: **70254.4854439914**; baseline MAE: **75887.5**; MAE skill: **0.29207708779443253**.
- Полные параметры и хеши сохранены в summary. В Git включены только выбранные JSON и короткий лог; CSV, bundle, база Prefect, `dvc.lock` и весь `reports/` в diff не входят.

## Решение и риск

Граница gate — `MAE <= maximum_mae`, поэтому точное равенство допускается. Сравнение использует полное числовое значение MAE из отчёта. Альтернатива со строгим `<` отвергала бы допустимую границу. Автоматический retry при превышении порога не выбран: при тех же данных, модели и параметрах результат детерминирован; восстановление меняет конфигурацию нового run.

Риски утечки train в оценку и выбора неверного baseline покрыты независимым расчётом test-метрик. Изменение bundle после train обнаруживается по SHA256, неподдерживаемый формат — проверяющим loader. Хеш сверяется с training-report; используется собственный доверенный bundle проекта.

## Review и использование ИИ

- **Review Кирилла:** проверен [PR #92](https://github.com/haiksarg/T26_MLOps/pull/92), head `b1d03088825a6f4b068808cee8f18f7736fa49c1`. Локально **439 passed**, включая 15 тестов orchestration; Ruff lint/format без замечаний. Реальный успешный flow `0702a0fc-dba7-4ae6-9fb7-6c7cf0a30525` завершил четыре стадии. При удалённом longitude flow `e072e802-6422-433f-be95-71107f674cd9` завершился Failed на validate, exit 1; остался только `01-validation.json` с `passed=false`, `error.kind=contract_violation` и `required_columns`. Retry validate — 0; downstream и summary отсутствуют. Исходный образец не менялся. [Опубликованное review — Approve](https://github.com/haiksarg/T26_MLOps/pull/92#pullrequestreview-6307003718), [комментарий к строке 150](https://github.com/haiksarg/T26_MLOps/pull/92#discussion_r4894244858): flow-тест проверяет отказ и отчёты, но не замечает включение retry; мутация `retries=1` в отдельной копии сохранила результат 1 passed.
- ИИ использовался как вспомогательный инструмент при анализе и подготовке тестов. Результаты проверены pytest, Ruff и реальными запусками Prefect с сохранёнными JSON и логом.

## Команды выполненных сценариев

```bash
python -m housing_price.orchestration --data data/housing_sample.csv --contract data/contract.json --run-dir reports/prefect/lr9-mourberg-success-01
python -m housing_price.orchestration --data data/housing_sample.csv --contract data/contract.json --run-dir reports/prefect/lr9-mourberg-gate-01 --maximum-mae 0
python -m housing_price.orchestration --data data/housing_sample.csv --contract data/contract.json --run-dir reports/prefect/lr9-mourberg-success-02
python -m ruff check .
python -m ruff format --check .
python -m pytest -q tests/orchestration
python -m pytest -q
```

Для повторения увеличь суффикс каталога: эти три каталога уже существуют. Локальные данные Prefect размещены в отдельном `PREFECT_HOME` и в Git не включены.
