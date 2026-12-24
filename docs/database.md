# SQLite для UC-4 · контракт 2.0

Модуль хранит снимки GitLab и историю меток авторов. Для работы нужны Python 3.11+ и встроенный SQLite 3.24+. Для тестов нужен pytest. Проверено на Python 3.12.14, SQLite 3.53.1, pytest 9.2.0.

## Запуск из корня проекта

В PowerShell откройте каталог с README.md и examples. Эти команды работают без активации окружения.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.2.0
.\.venv\Scripts\python.exe -m pytest -q tests -k database
```

В Linux или macOS выполните следующие команды.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pytest==9.2.0
python -m pytest -q tests -k database
```

Тесты работают с временными файлами без сети. Для демонстрации сохраните блок ниже как demo_db.py в корне проекта и выполните `python demo_db.py`. В Windows можно использовать `py demo_db.py`. Для повторного запуска оставьте файл базы на месте.

```python
from pathlib import Path
import json
from database import normalize_snapshot, init_db, save_dataset, get_catalog, load_selection

def read(name):
    return json.loads(Path("examples", name + ".json").read_text(encoding="utf-8"))

db = "data/shop-demo.sqlite"
snapshot = normalize_snapshot(read("measured"))
assert snapshot == read("snapshot")
init_db(db)
version = save_dataset(db, snapshot, read("actors"))
assert version == save_dataset(db, snapshot, read("actors"))
assert get_catalog(db, version) == dict(read("catalog"), dataset_id=version)
selection = load_selection(db, version, read("filters"))
assert selection == dict(read("selection"), dataset_id=version)
mrs = selection["snapshot"]["merge_requests"]
print("Версия", version)
print("MR в снимке", len(snapshot["merge_requests"]))
print("MR в v1", [m["mr_id"] for m in mrs])
print("Операций", sum(f["additions"] + f["deletions"] for m in mrs for f in m["files"] if f["complete"]))
```

## Как подключить модуль

Участник № 4 вызывает функции из `database/__init__.py` в порядке из примера. В объекте selection участник № 2 получает разметку всех выбранных авторов за все интервалы. Его функция build_report определяет категорию при создании MR и считает доли. Объект каталога доступен независимо от дат отчёта.

- `normalization.py` проверяет measured, сохраняет регистр пути и приводит время к UTC. Сравнение выполняется по datetime с микросекундной точностью. У неизвестного родителя оставляем доступную часть дерева и предупреждение. Неизвестная группа проекта и цикл вызывают ValueError.
- `database.py` открывает файловую базу, включает внешние ключи, закрывает соединение. Только init_db создаёт файл и папку. Для чтения используется режим ro. Отсутствие базы даёт RuntimeError, отсутствие версии или объекта каталога даёт LookupError.
- `schema.sql` задаёт таблицы и индексы. `importer.py` вычисляет dataset_id как SHA-256 канонического JSON снимка и разметки без captured_at. Время импорта назначает SQLite. Сортировка и удаление точных повторов делают ID устойчивым. Изменение данных, источника или разметки создаёт новую версию. Повтор того же набора сохраняет время первого импорта.
- Запись всей версии проходит в одной транзакции. При параллельной загрузке первичный ключ datasets защищает от повторов. Только конфликт этого ключа означает успешный повтор. Ошибка во вложенных строках откатывает весь импорт.
- `history.py` сохраняет разные основания разметки. При пересечении интервалов на момент создания MR передаёт ambiguous_label. Начало входит в интервал, конец исключается. При отсутствии конца метка действует бессрочно.
- `queries.py` отбирает merged в main. Период определяется по merged_at в границах [start, end). Если даты нет, MR остаётся в релизе и всей истории, в период не попадает. Предупреждение сохраняется. Если карта ссылается на отсутствующий MR, состав считается неизвестным согласно ТЗ интеграции GitLab. Известный пустой релиз возвращается без unknown_membership.

## Ключи и выборка

Все ключи начинаются с dataset_id. Группа ссылается на родителя, проект может быть личным. Внутри проекта MR определяется по локальному номеру. У файла к ключу MR добавляется путь. В users хранятся ID, в user_history — интервалы, источник и тип. Автор и выполнивший слияние пользователь хранятся отдельно. Предупреждения привязаны к снимку и при наличии к проекту, MR и пути.

Индекс project_time помогает искать MR проекта и поддерживает выборки по времени. В текущей реализации границы периода проверяются в Python после отбора кандидатов, чтобы учесть дробные секунды и пропуски. Индексы mr_author и actor_period служат для поиска по автору и истории. Ключ release_mr защищает от повторения связи, mr_tags поддерживает обратный поиск тегов.

Один MR входит в несколько релизов. Если соединить два файла с двумя тегами, получится четыре строки. EXISTS проверяет только наличие связи. Файлы и метки читаются отдельно.

```sql
SELECT m.project_id, m.mr_id
FROM merge_requests AS m
WHERE m.dataset_id = :version AND m.project_id = 7
  AND m.state = 'merged' AND m.target_branch = 'main'
  AND EXISTS (
      SELECT 1 FROM release_mr AS r
      WHERE r.dataset_id = m.dataset_id AND r.project_id = m.project_id
        AND r.mr_id = m.mr_id AND r.tag = 'v1'
  )
ORDER BY m.mr_id;
```

## Аудит двух версий

Подставьте параметры old и new через sqlite3. Запрос выводит старые и новые основания отдельными строками, включая снятые метки и спорные интервалы. В столбцах old_type и new_type видно, к какой версии относится тип. Даты загрузки даны в UTC.

```sql
SELECT h.author_id, h.valid_from, h.valid_to,
       CASE WHEN h.dataset_id = :old THEN h.type END AS old_type,
       CASE WHEN h.dataset_id = :new THEN h.type END AS new_type,
       h.source, d.labels_version, d.imported_at, d.dataset_id
FROM user_history AS h JOIN datasets AS d USING(dataset_id)
WHERE h.dataset_id IN (:old, :new)
ORDER BY h.author_id, h.valid_from, d.imported_at, d.dataset_id, h.source;
```

## Контрольные результаты

В tests/test_database.py проверены эталоны, повторные и параллельные импорты, откат при отказе на третьем файле, фильтры, вложенность, пропуски, история и конфликты. Для Shop получен ID `8a509e829c31d67191acf40284560e0b931aa1fea3abc3257e52854f0a085dae`.

| Проверка | Ожидалось | Получено |
|---|---|---|
| Снимок после повторного импорта | 6 MR | 6 MR |
| Релиз v1 | 4 MR, 4 файла, 400 операций | 4 MR, 4 файла, 400 операций |
| 2–3 декабря 2026 UTC | !2 и !3, 250 операций | !2 и !3, 250 операций |
| Смена типа автора 103 | Старая версия доступна | Обе версии доступны |

Проверены данные Shop. Для большого проекта стоит измерить время чтения и при необходимости заменить отдельные запросы файлов пакетными. Живой GitLab, построение отчёта, API и CSV требуют остальных модулей команды.
