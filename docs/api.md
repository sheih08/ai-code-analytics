# Отчёты и HTTP API UC-4

## Запуск без сети

После [установки зависимостей](../README.md#подготовка-окружения) открой корень проекта. Нужны пакеты `database` и `analytics` на одном уровне с `reporting`. Для экрана нужен также `app.py` с пакетом `interface`. В этом сценарии не используются GitLab и токен. Все пути указаны относительно корня.

**Windows PowerShell**. Если окружение не активировано, замени `python` на `.\.venv\Scripts\python.exe`.

```powershell
$env:UC4_DB_PATH = 'data/shop.sqlite'
$env:UC4_DEMO = '0'
$result = python -m reporting.refresh --db $env:UC4_DB_PATH --measured examples/measured.json --labels examples/actors.json
if ($LASTEXITCODE -ne 0 -or $result -notmatch '^dataset_id=(\S+)') { throw 'Ошибка импорта' }
$env:UC4_DATASET_ID = $Matches[1]
$result
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

**Linux / WSL (Bash)**

```bash
export UC4_DB_PATH=data/shop.sqlite UC4_DEMO=0
result=$(python -m reporting.refresh --db "$UC4_DB_PATH" --measured examples/measured.json --labels examples/actors.json) || exit 1
echo "$result"
id=${result#dataset_id=}
export UC4_DATASET_ID="${id%% *}"
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

В браузере открой [сводку v1](http://127.0.0.1:8000/analytics/summary?project_id=7&release_tag=v1), [полный отчёт](http://127.0.0.1:8000/analytics/report?project_id=7&release_tag=v1) и [CSV](http://127.0.0.1:8000/reports/export?project_id=7&release_tag=v1). Описание схем доступно по [локальному адресу OpenAPI](http://127.0.0.1:8000/openapi.json). Для страницы [Swagger UI](http://127.0.0.1:8000/docs) браузеру может понадобиться доступ к внешним ресурсам.

Ожидается 6 MR в импорте и 4 в отчёте. Из 400 операций 150 относятся к ИИ, 200 к людям и 50 к авторам без метки. CSV содержит заголовок и четыре записи.

Для проверки интерфейса останови Uvicorn сочетанием Ctrl+C и в том же терминале запусти `python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false`. Выбери Shop → Релиз → v1 → Применить. В разделе ИИ будут !1 и !3. У !3 открой файл `tests/test_api.py`. Скачивание CSV охватывает всю выборку отчёта.

## Python для Streamlit

```python
import os
from reporting.service import get_catalog, get_report, export_csv

path = os.environ["UC4_DB_PATH"]
version = os.environ["UC4_DATASET_ID"]
catalog = get_catalog(path, version)
report = get_report(path, version, {"project_id": 7, "release_tag": "v1"})
csv_bytes = export_csv(report)
```

Сервис дополняет пропущенные фильтры значением `None`, приводит время к UTC и один раз запрашивает выборку у `database.load_selection`. Аналитика `analytics.build_report` рассчитывает показатели. Экспорт использует полученный объект. Чтение существующего снимка не запускает обновление.

## Запросы

Все маршруты используют GET. Путь к БД задаёт сервер в `UC4_DB_PATH`. У каждого запроса доступен `dataset_id`, который имеет приоритет над `UC4_DATASET_ID`. Для сравнения версий передавай один и тот же ID во все запросы конкретного отчёта. Обновление доступно только через командную строку.

| Маршрут | Параметры помимо dataset_id | Поля |
|---|---|---|
| `/projects` | Нет | dataset_id, projects, groups |
| `/releases` | project_id | dataset_id, releases с membership_known |
| `/agents` | Нет | meta, agents, warnings за всю историю |
| `/analytics/report` | Фильтры | Все разделы [контракта](specs/00_Common_Contract.md) |
| `/analytics/summary` | Фильтры | meta, summary, warnings |
| `/analytics/agents` | Фильтры | meta, agents, warnings |
| `/analytics/projects` | Фильтры | meta, projects, groups, warnings |
| `/analytics/details` | Фильтры | meta, merge_requests, files, warnings |
| `/reports/export` | Фильтры и format | Файл uc4-report.csv по умолчанию или uc4-report.json |

Фильтры `project_id` и `group_id` принимают положительные целые числа и исключают друг друга. Для `release_tag` нужен проект без дат. Для периода задай обе даты `start` и `end` с часовым поясом в ISO 8601. Начало включено, конец исключён. Знак плюса в URL кодируется как `%2B`. Без параметров возвращается вся история. Повторные и неизвестные параметры отклоняются.

[Период 2–3 декабря](http://127.0.0.1:8000/analytics/report?project_id=7&start=2026-12-02T00:00:00Z&end=2026-12-04T00:00:00Z) даёт !2 и !3, 250 операций и 20 % ИИ. [Выгрузка JSON](http://127.0.0.1:8000/reports/export?project_id=7&release_tag=v1&format=json) содержит полный объект в UTF-8. CSV использует UTF-8 с BOM, запятую и строку для каждого файла. Если у MR нет файлов, путь остаётся пустым. `complete` показывает полноту файла или MR без файлов, `mr_complete` относится ко всему MR. Пустое число отличается от нуля. Теги и фильтры сериализованы как JSON. Опасные для электронных таблиц текстовые значения получают ведущий апостроф.

| HTTP | Что проверить |
|---|---|
| 200 | `meta.status` принимает ok, empty или partial. При partial смотри warnings |
| 422 | Состав и формат параметров |
| 404 | Существование версии, проекта, группы и тега |
| 503 | Настройки процесса, установленные пакеты, доступность SQLite |
| 500 | Внутреннюю ошибку или нарушение структуры сохранённых данных |

## Проверка закрытого проекта

Эта проверка доступна участнику с правом чтения проекта 90267001. Понадобятся его файлы `config/actors.json`, `config/releases.json` и переданный через окружение `GITLAB_TOKEN` с правом read_api. Примеры Shop для этого проекта не подходят. Команды PowerShell выполняются в активированном окружении. Для проверки чтения токен удаляется из текущего процесса PowerShell после импорта.

```powershell
$env:UC4_DB_PATH = 'data/lab.sqlite'
$env:UC4_DEMO = '0'
$result = python -m reporting.refresh --db $env:UC4_DB_PATH --base-url https://gitlab.com --project-id 90267001 --release-map config/releases.json --labels config/actors.json
if ($LASTEXITCODE -ne 0 -or $result -notmatch '^dataset_id=(\S+)') { throw 'Ошибка импорта' }
$env:UC4_DATASET_ID = $Matches[1]
$env:UC4_DATASET_ID | Set-Content -Encoding ascii data/lab-id.txt
Remove-Item Env:GITLAB_TOKEN -ErrorAction SilentlyContinue
@'
import os
from reporting.service import get_report, export_csv
path = os.environ["UC4_DB_PATH"]
version = os.environ["UC4_DATASET_ID"]
for tag, expected in [("v1", (400, 150, 200, 50)), ("v2", (200, 40, 100, 60))]:
    filters = {"project_id": 90267001, "release_tag": tag}
    report = get_report(path, version, filters)
    summary = report["summary"]
    values = tuple(summary[k + "_changes"] for k in ("total", "ai", "human", "unknown"))
    print(version, tag, values, summary["ai_percentage"])
    assert report["meta"]["status"] == "ok" and values == expected
    assert report == get_report(path, version, filters)
    assert export_csv(report).startswith(b"\xef\xbb\xbf")
'@ | python -
if ($LASTEXITCODE -ne 0) { throw 'Проверьте состав релиза и предупреждения' }
```

Результат сверяется с учебной версией проекта из контракта. Если проект изменился, зафиксируй фактический ID и расхождения. Для повторного чтения с участником № 3 используй тот же файл БД и ID из `data/lab-id.txt`. БД, токен и конфигурацию проекта в Git не добавляй.
