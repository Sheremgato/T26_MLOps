# Карточка ЛР9 — Айк Саргсян

- **Студент:** Саргсян Айк Андраникович, Т26УПМО-Т.МО41, команда №4, `@haiksarg`.
- **Задача и версия:** [#86](https://github.com/haiksarg/T26_MLOps/issues/86), [PR #85](https://github.com/haiksarg/T26_MLOps/pull/85), исходный коммит прогона `bd9db10`.
- **Роль:** `train`, типизированные параметры Prefect flow и CI smoke. На ЛР8 отвечал за общий workflow и обязательные проверки.
- **Вклад:** [обучение и запись модели](../../src/housing_price/orchestration_stages.py), [flow и CLI](../../src/housing_price/orchestration.py), [тесты стадий](../../tests/orchestration/test_training_stages.py). Критерий — недоступный путь модели останавливает flow на `train`.
- **Успешный запуск:** `idealistic-puffin`, ID `c4b19e5c-827f-4a0a-b253-4a03ef6a314e`, четыре стадии Completed. [Summary с параметрами, путём модели и обоими SHA256](lr9-haiksarg/run-summary.json).
- **Параметры и метрики:** RF, 10 деревьев, глубина 12, seed 42, порог MAE 100000. На тестовой части образца MAE 53722.5, RMSE 70254.49, baseline MAE 75887.5, MAE skill 0.2921.
- **Отказ:** `artificial-cassowary`, ID `2232fafb-3fe1-48f0-a1ee-df0e715d56d4`. Первый отказ — `train-a62`, `FileExistsError` (errno 17), родительский путь модели был файлом. `evaluate` не запустился. [Сводка отказа по журналу](lr9-haiksarg/train-failed.json).
- **Повтор и восстановление:** 0 retries для `train`. Выбрать новый run directory и доступный путь bundle. Стандартный путь внутри нового каталога завершил все стадии.
- **Решение и риск:** sklearn pipeline обучается только на train, отдельная стадия оценивает test. Обучение трансформаций до split создало бы утечку. Модель публикуется атомарно по явно выбранному пути, JSON-отчёты и хеши связывают файлы с запуском.
- **Ревью:** [PR #85](https://github.com/haiksarg/T26_MLOps/pull/85) открыт для командной интеграции и ревью.
- **Использование ИИ:** Codex реализовал часть Айка и выполнил проверки. Результаты подтверждены локальным журналом Prefect, JSON и 427 тестами.
