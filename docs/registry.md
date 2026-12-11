# ЛР10 — MLflow Registry и выпуск модели

Registered model команды №4 — `team-04-housing-price-regressor`. Gate регрессии сравнивает
MAE из Prefect summary с максимальным допустимым MAE. Для smoke на учебном образце
порог демонстрации — 100000.

## Подготовка

В Python 3.12:

```bash
python -m pip install -e ".[dev,tracking,orchestration]"
mlflow --version
mlflow server --backend-store-uri sqlite:///mlflow.db --artifacts-destination ./mlartifacts --host 127.0.0.1 --port 5000
```

Команды запуска ниже выполняются во втором терминале из чистого Git checkout. Укажите полный
SHA из `git rev-parse HEAD` вместо `GIT_SHA` и реальные логины вместо `AUTHOR` и `REVIEWER`.

```bash
python -m housing_price.orchestration --data data/housing_sample.csv --contract data/contract.json --run-dir reports/prefect/lr10-a --n-estimators 10
python -m housing_price.orchestration --data data/housing_sample.csv --contract data/contract.json --run-dir reports/prefect/lr10-b --n-estimators 20
python -m housing_price.registry register --tracking-uri http://127.0.0.1:5000 --model reports/prefect/lr10-a/model.joblib --data reports/prefect/lr10-a/prepared.csv --summary reports/prefect/lr10-a/run-summary.json --source-commit GIT_SHA --candidate-author AUTHOR --output reports/registry/lr10-a.json
```

Bundle загружайте из собственного успешного Prefect run. Registry хранит sklearn-модель в skops.
Input example синтетический. В JSON регистрации есть exact URI, candidate URI, прочитанные tags,
идентификаторы обоих запусков и результат smoke prediction. Дубликат артефакта использует
существующую версию.

## Выпуск и отказ

1. Передайте JSON регистрации отдельному ревьюеру. Он сверяет версию, SHA, метрики, signature и smoke.
2. Выполните promotion с **номером версии из одобренного отчёта**. Укажите фактический логин
   человека, который одобрил выпуск.
3. Зарегистрируйте run B аналогично run A, меняя пути на `lr10-b`. Повторите ревью и promotion версии B.
4. Для отклонённого кандидата повторите команду register с `--maximum-mae 0` и новым выходным JSON.
   Сверьте причину и одинаковые значения champion до и после.
5. Верните предыдущий champion по номеру из release manifest. Rollback загружает версию
   по alias и сохраняет smoke prediction. Версии остаются в Registry.

```bash
python -m housing_price.registry promote --tracking-uri http://127.0.0.1:5000 --reviewed-version 1 --approved-by REVIEWER --output reports/registry/lr10-release-a.json
python -m housing_price.registry promote --tracking-uri http://127.0.0.1:5000 --reviewed-version 2 --approved-by REVIEWER --output reports/registry/lr10-release-b.json
python -m housing_price.registry rollback --tracking-uri http://127.0.0.1:5000 --target-version 1 --reason controlled-lr10-drill --approved-by REVIEWER --output reports/registry/lr10-rollback.json
```

Номера 1 и 2 приведены для пустой базы. Выполняйте изменение aliases последовательно.
В CI проверяется регистрация в отдельной временной SQLite и повторное использование версии.
База, файлы моделей и хранилище артефактов остаются локально.
