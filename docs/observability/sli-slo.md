# SLI и SLO для POST /predict

| SLI | Какие ответы учитываем | Хороший и плохой ответ | Цель за 15 минут |
|---|---|---|---|
| Доступность предсказаний | Ответы 2xx и 5xx на POST /predict. Это наблюдаемое приближение числа валидных запросов | 2xx — хороший. 5xx, включая 503 при неготовой модели, — плохой | ≥ 99% при ≥ 50 ответах из этой выборки |
| Задержка предсказаний | Все ответы POST /predict, которые попали в общий histogram | ≤ 500 мс — хороший. > 500 мс — плохой | ≥ 95% при ≥ 50 измерениях |

422 — отказ валидации входа. Для доступности он вне числителя и знаменателя. Общий histogram не содержит `status`, поэтому 422 и 5xx входят в SLI задержки. Быстрые отказы могут улучшить оценку, а медленные — ухудшить. Поэтому при интерпретации смотрим отдельно на частоты 422 и 5xx. Точная оценка успешных ответов потребовала бы отдельного histogram с ограниченными исходами или только для успешных предсказаний.

Если Prometheus видит `up=0`, проблема относится к доступности сбора метрик. Если target вообще отсутствует, проверяем конфигурацию scrape отдельно. Оба SLI отбрасывают результат, пока хотя бы один target этого сервиса в текущем срезе DOWN. Для истории проверьте `min_over_time(up{job="housing-price-api"}[15m])`. Пропуски scrape ограничивают полноту оценки даже после восстановления. Если target UP, но ответов меньше 50, SLO за окно не оценивается. Пустое окно не даёт оснований заявить 100% доступности или нулевую задержку.

## Доступность

```promql
(
  sum by (job) (
    increase(http_requests_total{job="housing-price-api",method="POST",route="/predict",status=~"2.."}[15m])
  )
  or on (job)
  0 * sum by (job) (
    increase(http_requests_total{job="housing-price-api",method="POST",route="/predict",status=~"2..|5.."}[15m])
  )
)
/
sum by (job) (
  increase(http_requests_total{job="housing-price-api",method="POST",route="/predict",status=~"2..|5.."}[15m])
)
and on (job)
sum by (job) (
  increase(http_requests_total{job="housing-price-api",method="POST",route="/predict",status=~"2..|5.."}[15m])
) >= 50
and on (job)
min by (job) (up{job="housing-price-api"}) == 1
```

Запасной ноль в числителе нужен, когда уже есть 5xx, а серия 2xx ещё не появилась. Для отдельной диагностики 422 используйте `sum by (job) (increase(http_requests_total{job="housing-price-api",method="POST",route="/predict",status="422"}[15m]))`. Prometheus оценивает рост по scrape, поэтому он может отличаться от точного числа ответов в отчёте клиента. Перед короткой нагрузкой дайте Prometheus снять начальные значения обеих серий.

## Доля ответов не медленнее 500 мс

```promql
sum by (job) (
  increase(http_request_duration_seconds_bucket{job="housing-price-api",method="POST",route="/predict",le="0.5"}[15m])
)
/
sum by (job) (
  increase(http_request_duration_seconds_count{job="housing-price-api",method="POST",route="/predict"}[15m])
)
and on (job)
sum by (job) (
  increase(http_request_duration_seconds_count{job="housing-price-api",method="POST",route="/predict"}[15m])
) >= 50
and on (job)
min by (job) (up{job="housing-price-api"}) == 1
```

Bucket `le="0.5"` содержит все ответы до 0,5 секунды включительно. Граница совпадает с целью SLO, поэтому доля хороших ответов не требует интерполяции между buckets.

## Оперативный алерт

[HousingPriceHighP95Latency](../../monitoring/prometheus/alert-latency.yml) оценивает p95 за 2 минуты по тому же маршруту при ≥ 20 измерениях и работающем scrape. p95 должен превышать 0,5 секунды непрерывно 2 минуты. Короткое окно быстрее показывает деградацию, 15-минутное окно используется для оценки SLO.

`histogram_quantile` оценивает p95 между границами classic histogram. `sum by (job, le)` сохраняет верхнюю границу каждого bucket. `rate` применяется к каждой серии до суммирования, чтобы корректно учитывать сброс счётчика при перезапуске процесса. [Runbook](../runbooks/housing-price-latency.md)
