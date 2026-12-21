# Прогноз месячных продаж сигарет в Канаде

После закрытия месяца рыночный аналитик вводит последние 12 объёмов продаж и получает оценку на следующий месяц в млн стиков. Путь В, классическое машинное обучение. На 53 контрольных месяцах Ridge снизила MAE со 125.38 до 72.70 млн стиков относительно того же месяца год назад.

[Паспорт проекта и разбор ошибок](project_passport.md) · [Результаты по месяцам](artifacts/predictions.csv) · [Проверки Airflow](artifacts/airflow.json) · [Эксперименты MLflow](artifacts/mlflow.json)

![Фактические продажи, два прогноза и помесячная ошибка](artifacts/forecast.png)

## Источник и границы

Источник — Statistics Canada, [таблица 16-10-0044-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1610004401), [условия использования](https://www.statcan.gc.ca/en/reference/licence). В репозитории сохранён [исходный CSV](data/1610004401_databaseLoadingData.csv) за 2004–2025 годы. Используются Canada, Cigarettes [2402.20], Total sales. Единица исходного ряда — тысяча сигарет. Для перевода в миллионы значение делится на 1000. Расчёты и интерпретация выполнены для учебного проекта. Для воспроизведения используйте сохранённый снимок.

## Запуск на Windows

Откройте папку canada-sales внутри mlops в VS Code. Включите Docker Desktop с Linux-контейнерами. На компьютере нужны Git, Docker Compose и Python 3.10 или новее. Внутри образов используется Python 3.12. Команды для PowerShell выполняются из папки с compose.yaml. Внешние ключи не нужны. Для первой установки нужен интернет. На время сборки оставьте несколько ГБ свободного места.

```powershell
python docker_check.py
```

Команда собирает API с обучением на открытом CSV, запускает тесты, проверяет HTTP, переключает версию на baseline и восстанавливает active. Ожидается Docker OK. Подтверждение сохраняется в artifacts/local/docker.json. [Swagger](http://127.0.0.1:8000/docs) остаётся доступен. Для просмотра и остановки используйте следующие команды.

```powershell
docker compose logs api
docker compose stop api
```

Для отдельного запуска API достаточно `docker compose up -d --build api`. Проверка вручную выполняется командой `docker compose exec -T api python smoke.py active`.

## Пример запроса

Передайте 12 чисел от самого старого месяца к последнему закрытому. В примере использованы январь–декабрь 2025. Для активной модели прогноз на январь 2026 составляет 834.808 млн стиков. Факта за этот месяц в выгрузке нет.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/version
$body = '{"month":"2026-01-01","sales":[850.835,817.232,971.340,1050.092,1146.577,1133.044,1196.125,997.721,1070.145,1103.902,919.151,1035.876]}'
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post -ContentType application/json -Body $body
```

Ответ содержит sales, version и request_id. Заголовок X-Request-ID доступен также при ошибке ввода. Для ручного отката задайте `$env:MODEL_VERSION='baseline'`, выполните `docker compose up -d --force-recreate api`, после готовности выполните `docker compose exec -T api python smoke.py baseline`. Для возврата задайте `$env:MODEL_VERSION='active'` и повторите перезапуск с проверкой active.

## Airflow и MLflow в Docker

Для этого блока сборку API можно выполнить отдельно. Airflow работает в своём окружении внутри lab. Существующую установку на Windows менять не требуется.

```powershell
$env:GIT_SHA = git rev-parse HEAD
docker compose --profile lab build lab
docker compose --profile lab run --rm lab
docker compose --profile lab up -d mlflow
```

Выполняются три реальных локальных запуска DAG через dag.test() без постоянного планировщика. Во втором запуске ожидается BLOCK в validate. Успешное завершение всей проверки отмечено Airflow OK и Registry OK. Результаты записываются в artifacts/local. [MLflow](http://127.0.0.1:5000) показывает эксперимент canada-sales и модель monthly-sales. Номера версий растут при каждом новом выпуске. В контейнерах используется том labdata. Для проверки именно модели из DAG после сборки API выполните

```powershell
docker compose stop api
docker compose --profile lab up -d release
docker compose --profile lab exec -T release python smoke.py active
docker compose --profile lab stop
```

Сервис api обучает модель при сборке, release берёт опубликованную модель из тома. Запускайте их по очереди, оба используют порт 8000. При необходимости остановите старый проект, занявший порты 5000 или 8000.

## Запуск без Docker

Для локальной установки проверен Python 3.12 в Linux. Ниже команды Bash. В Windows используйте соответствующий интерпретатор .venv/Scripts/python.exe. Для Airflow нужен Linux, WSL2 либо контейнер.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python benchmark.py
python pipeline.py
python -m unittest -v
python pipeline.py validate
python -m uvicorn app:create_app --factory --port 8000 --no-access-log
```

Во втором терминале в том же окружении выполните `python smoke.py active`. Для демонстрации отказа в Bash используйте `RELEASE=broken python pipeline.py validate`. Ненулевой код возврата ожидаем. Для повторной генерации графика установите matplotlib и выполните `python chart.py`.

## Полный локальный прогон в Linux

```bash
.venv/bin/python -m pip install -r tracking.txt
python3.12 -m venv .venv-air
.venv-air/bin/python -m pip install -r airflow.txt
export MODEL_PYTHON="$PWD/.venv/bin/python"
export AIRFLOW_HOME="$PWD/state/airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export GIT_SHA=$(git rev-parse HEAD)
.venv-air/bin/airflow db migrate
.venv-air/bin/python airflow_check.py
.venv/bin/python export.py
.venv/bin/mlflow ui --backend-store-uri "sqlite:///$PWD/state/mlflow.db" --port 5000
```

Локальный прогон обновит файлы отчёта в artifacts. Для записи экспериментов без Airflow доступна команда `TRACK=1 .venv/bin/python pipeline.py`. Трекинг использует SQLite. MLflow хранит веса, параметры, метрики и версии локально. При переносе проекта в другую папку повторите прогон, поскольку пути в хранилище MLflow абсолютные.

## Как устроен выпуск

| Команда | Результат |
|---|---|
| python pipeline.py prepare | Проверка 264 месяцев, формирование train.csv, test.csv и контрольных сумм |
| python pipeline.py evaluate | Модель, прогнозы и MAE трёх вариантов, при TRACK=1 также MLflow |
| python pipeline.py validate | Проверка порога, сравнение с резервом и проверка контрольных сумм |
| python pipeline.py publish | Повторная проверка, регистрация при TRACK=1, атомарное переключение active.json |

Вызов без аргументов выполняет все шаги. Рабочие файлы хранятся в state. Не запускайте две записи в одну папку одновременно. При сбое валидации старый active.json остаётся действующим. После смены active.json перезапустите сервис. Параметры передаются через переменные окружения, пример в .env.example. Для ручного запуска Python задайте переменные в терминале.

[Набор API v1](eval/cases.jsonl) содержит 12 обычных запросов, две границы и шесть ошибочных случаев. Для обычных дат тест сверяет факт и совпадение ответа API с прогнозом соответствующей версии, на границах проверяет успешный ответ и неотрицательный объём, при некорректном вводе ожидает HTTP 422. Основная MAE рассчитывается на всех [53 месяцах](artifacts/test.csv) с одинаковыми входами. Изменения данных и правил требуют новой версии набора, описания причины и повторной оценки.

## CI и диагностика

GitHub Actions выполняет [workflow](../.github/workflows/canada-sales.yml) при push или pull request. Он устанавливает зависимости, обучает модель, проверяет порог, тесты, сборку и HTTP. Доступ к MLflow и ключи в CI не требуются. Код 422 означает ошибку даты, длины ряда или диапазона. Если отсутствует state/active.json, сначала запустите pipeline. При BLOCK проверьте state/scores.json, gate.json и версии входов. При сбое DAG проверьте первый упавший шаг и наличие каталогов данных. Для сверки запросов используйте request_id из ответа и JSON в журнале. Подробные критерии отката в паспорте.
