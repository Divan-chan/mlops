# Прогноз месячных продаж сигарет в Канаде

Сервис помогает аналитику оценить продажи на следующий месяц по фактам за последние 12 месяцев. Данные взяты из [Statistics Canada, таблица 16-10-0044-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1610004401). В [исходном CSV](data/1610004401_databaseLoadingData.csv) доступны 264 месяца с января 2004 по декабрь 2025 года. Показатель Total sales переведён из тысяч в млн стиков.

## Результаты

На тесте с августа 2021 по декабрь 2025 года средняя абсолютная ошибка Ridge была **на 42% ниже**, чем у сезонного прогноза. Каждый прогноз использует только данные, доступные до начала месяца.

| Модель | MAE, млн стиков | WAPE |
|---|---:|---:|
| Продажи за тот же месяц прошлого года | 125.38 | 10.71% |
| Ridge | 72.70 | 6.21% |

[Паспорт и разбор ошибок](project_passport.md), [График](artifacts/forecast.png), [Прогнозы по месяцам](artifacts/predictions.csv), [GitHub Actions](https://github.com/Divan-chan/mlops/actions/workflows/canada-sales.yml)

## Быстрый запуск

Из корня репозитория выполните команды в PowerShell. Нужны Git, Python 3.10+ и Docker Desktop с Linux-контейнерами. Достаточно CPU. Данные входят в проект, ключи не требуются.

```powershell
Set-Location canada-sales
python docker_check.py
```

Команда собирает образ, проверяет API, переключает сервис на резервную модель и возвращает Ridge. После сообщения `Docker OK` откройте [Swagger](http://127.0.0.1:8000/docs). Остальные команды выполняются из папки `canada-sales`.

<details>
<summary>Пример прогноза и проверка сервиса</summary>

Передайте первый день прогнозируемого месяца и 12 объёмов продаж в млн стиков от самого раннего к последнему.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/version
$body = '{"month":"2026-01-01","sales":[850.835,817.232,971.340,1050.092,1146.577,1133.044,1196.125,997.721,1070.145,1103.902,919.151,1035.876]}'
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post -ContentType application/json -Body $body
```

Ожидаемый прогноз на январь 2026 года составляет 834.808 млн стиков. Ответ содержит `sales`, `version` и `request_id`. Факта за этот месяц в выгрузке нет.

</details>

<details>
<summary>Обучение, оценка и тесты без Docker</summary>

Путь В, регрессия в scikit-learn. Для локального запуска используйте Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python benchmark.py
.\.venv\Scripts\python pipeline.py
.\.venv\Scripts\python -m unittest -v
.\.venv\Scripts\python -m uvicorn app:create_app --factory --port 8000
```

Пайплайн готовит данные, сравнивает модели, проверяет качество и публикует выпуск. Каждый шаг доступен отдельно через `python pipeline.py prepare`, `evaluate`, `validate` или `publish`. MAE должна быть не выше 150 млн стиков и не хуже сезонного прогноза. Дополнительно проверяются [20 сценариев API](eval/cases.jsonl).

</details>

<details>
<summary>Airflow, MLflow и контроль выпуска</summary>

```powershell
$env:GIT_SHA = git rev-parse HEAD
docker compose --profile lab build lab
docker compose --profile lab run --rm lab
docker compose --profile lab up -d mlflow
```

DAG `monthly_sales` проходит успешный запуск, блокировку нулевого прогноза и повторный выпуск. Во втором запуске ожидается `BLOCK`. В конце должны появиться `Airflow OK` и `Registry OK`. В [MLflow](http://127.0.0.1:5000) откройте эксперимент `canada-sales` и модель `monthly-sales`.

Чтобы проверить зарегистрированный выпуск после сборки API, остановите основной сервис и подключите опубликованную модель.

```powershell
docker compose stop api
docker compose --profile lab up -d release
docker compose --profile lab exec -T release python smoke.py active
docker compose --profile lab stop
```

[Состояния DAG](artifacts/airflow.json), [Эксперименты](artifacts/mlflow.json), [Версии и контрольные суммы](artifacts/release.json)

</details>

<details>
<summary>CI, логи и устранение ошибок</summary>

[Сценарий Canada Sales](../.github/workflows/canada-sales.yml) запускается при изменениях в проекте через push или pull request. Для ручного запуска откройте [GitHub Actions](https://github.com/Divan-chan/mlops/actions/workflows/canada-sales.yml) и выберите Run workflow. После успешной проверки скачайте архив `docker-results` со страницы запуска.

| Что произошло | Что проверить |
|---|---|
| Ошибка 422 | Первое число месяца и 12 значений от 0.001 до 10000 |
| Порт 8000 занят | Остановите предыдущий сервис на этом порту |
| Выпуск заблокирован | Сравните метрики в `state/scores.json` с условиями в `gate.json` |
| Ошибка сервиса | Выполните `docker compose logs api` и найдите запрос по `request_id` |

Чтобы переключиться на сезонный прогноз, выполните команды ниже. Перед последней командой дождитесь готовности API.

```powershell
$env:MODEL_VERSION = 'baseline'
docker compose up -d --force-recreate api
docker compose exec -T api python smoke.py baseline
```

Чтобы вернуть Ridge, замените `baseline` на `active` в обеих командах и повторите весь блок.

[Примеры логов](artifacts/requests.jsonl), [время ответа](artifacts/latency.csv), [пороги мониторинга](project_passport.md)

</details>
