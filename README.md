# Z_OOP_4 — агрегат `TodoList` и слой Repository (лабораторная работа №4)

Учебное приложение **«Списки дел»**: FastAPI + PostgreSQL, доменная модель
с настоящим агрегатом и репозиторием. Четвёртая лабораторная работа —
это надстройка над CRUD из `Z_OOP_2` и вычисляемым `progress` из `Z_OOP_3`:
бизнес-логика вынесена из эндпоинтов в домен, а доступ к БД — за интерфейсом
репозитория.

## Главная идея

Эндпоинт **не трогает** ORM-модели и не пишет SQL. Сценарий всегда один:

```python
todo_list = await repository.get_by_id(list_id)  # 1. получили агрегат
todo_list.add_item("Молоко", "2 литра")          # 2. вызвали метод агрегата
await repository.save(todo_list)                 # 3. сохранили тем же репозиторием
```

Так инварианты (`progress = done / total`, «имя не пустое», «элемент
принадлежит этому списку») проверяются в момент изменения, а не «когда-нибудь
потом при сохранении».

## Слои и направление зависимостей

```
app/
├── api/             # HTTP: схемы, презентеры, эндпоинты, сборка приложения
├── domain/          # агрегат TodoList, сущность TodoItem, доменные ошибки
├── use_cases/       # сценарии: получить агрегат → вызвать метод → сохранить
├── repositories/    # TodoListRepository: SQLAlchemy- и in-memory-реализации
└── infrastructure/  # модели БД, engine/session, шина сообщений
```

Зависимости идут **только внутрь**: `api → use_cases → repositories → domain`.
Домен не знает ни про SQLAlchemy, ни про FastAPI — его можно тестировать
без базы.

## Агрегат `TodoList`

[`app/domain/todo_list.py`](app/domain/todo_list.py)

- Элементы лежат в приватном списке `_items`; наружу отдаются как **кортеж**
  через свойство `items` — `todo_list.items.append(...)` невозможен, обойти
  инварианты снаружи нельзя.
- Единственный легальный способ изменить состояние — методы агрегата:
  `rename`, `add_item`, `update_item`, `mark_done`, `mark_undone`,
  `remove_item`, `clear_items`.
- `add_item` **сам создаёт** `TodoItem` внутри агрегата: снаружи нельзя
  подсунуть «готовый» элемент из другого списка или с проставленным `id`.
- `TodoList.restore(...)` — отдельный конструктор для репозитория: собирает
  агрегат из строки БД, минуя валидацию пользовательского ввода (данные уже
  провалидированы при записи).
- `_removed_item_ids` — id элементов, удалённых в текущей сессии изменений.
  Это подсказка репозиторию, какие строки нужно удалить в БД.

Вычисляемые свойства: `total_count`, `done_count`, `progress` (0..100,
`Decimal` + `ROUND_HALF_UP`, два знака).

## Репозиторий

[`app/repositories/base.py`](app/repositories/base.py) — абстракция:

```python
await repo.get_by_id(list_id)   # -> агрегат TodoList
await repo.get_all(...)         # -> список агрегатов
await repo.save(todo_list)      # вставка или обновление вместе с элементами
await repo.delete(list_id)
```

[`app/repositories/todo_list_repository.py`](app/repositories/todo_list_repository.py) —
SQLAlchemy-реализация поверх `AsyncSession`. `save` сам разбирается, что
вставить, что обновить, а что удалить: сравнивает текущее состояние агрегата
с состоянием строк в сессии и учитывает `removed_item_ids`.

[`app/repositories/mappers.py`](app/repositories/mappers.py) — перевод
ORM ↔ домен. Модели БД остаются «глупыми» таблицами, домен — чистым.

## Лабораторная №3 внутри: вычисляемый `progress`

В таблице `todo_lists` **две** колонки-счётчика: `done_count` и `total_count`.
Колонки `progress` нет — значение вычисляется на лету и попадает только в
HTTP-ответ:

```
progress = done_count / total_count * 100   (0, если элементов нет)
```

Счётчики пересчитываются при каждом `save()` агрегата, поэтому остаются
корректными при добавлении, удалении и переключении `is_done`.

## HTTP API

| Метод | Путь | Назначение |
|---|---|---|
| `GET` | `/health` | проверка живости и соединения с БД |
| `GET` | `/todo-lists` | постраничный список списков (`limit`, `offset`) |
| `POST` | `/todo-lists` | создать список (можно сразу с элементами) |
| `GET` | `/todo-lists/{list_id}` | список с элементами и `progress` |
| `PATCH` | `/todo-lists/{list_id}` | переименовать |
| `PUT` | `/todo-lists/{list_id}` | полная замена (имя + элементы) |
| `DELETE` | `/todo-lists/{list_id}` | удалить вместе с элементами |
| `GET` | `/todo-lists/{list_id}/items` | элементы списка |
| `POST` | `/todo-lists/{list_id}/items` | добавить элемент |
| `GET` | `/todo-lists/{list_id}/items/{item_id}` | один элемент |
| `PATCH` | `/todo-lists/{list_id}/items/{item_id}` | частично обновить |
| `PUT` | `/todo-lists/{list_id}/items/{item_id}` | полностью заменить |
| `POST` | `/todo-lists/{list_id}/items/{item_id}/complete` | отметить выполненным |
| `POST` | `/todo-lists/{list_id}/items/{item_id}/reopen` | снять отметку |
| `DELETE` | `/todo-lists/{list_id}/items/{item_id}` | удалить элемент |

Для каждой сущности — свой модуль с функцией `init_routes(app)`:
[`app/api/todo_lists.py`](app/api/todo_lists.py) и
[`app/api/items.py`](app/api/items.py). Эндпоинты зарегистрированы через
`app.add_api_route(...)` классами с `__call__`, как в примере методички.

### Пример сессии

```bash
# создать список сразу с элементом
curl -X POST http://127.0.0.1:8000/todo-lists \
  -H "Content-Type: application/json" \
  -d '{"name":"Домашние дела","items":[{"name":"Молоко","text":"2 литра"}]}'

# добавить элемент
curl -X POST http://127.0.0.1:8000/todo-lists/1/items \
  -H "Content-Type: application/json" \
  -d '{"name":"Хлеб","text":"Бородинский"}'

# отметить выполненным — progress пересчитается
curl -X POST http://127.0.0.1:8000/todo-lists/1/items/1/complete

# прочитать список: здесь и виден progress
curl http://127.0.0.1:8000/todo-lists/1
```

Ответ на последний запрос:

```json
{
  "id": 1,
  "name": "Домашние дела",
  "items": [
    {"id": 1, "name": "Молоко", "text": "2 литра", "is_done": true},
    {"id": 2, "name": "Хлеб", "text": "Бородинский", "is_done": false}
  ],
  "done_count": 1,
  "total_count": 2,
  "progress": 50.0,
  "created_at": "2025-01-01T10:00:00Z",
  "updated_at": "2025-01-01T10:05:00Z"
}
```

## Запуск

```bash
# 1. зависимости
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# 2. настройки: скопировать и поправить
copy .env.example .env

# 3. база
python scripts/create_db.py     # флаг --drop пересоздаст базу
python scripts/apply_schema.py  # DDL из scripts/schema.sql (если AUTO_CREATE_SCHEMA=false)

# 4. приложение
python main.py                  # http://127.0.0.1:8000/docs
```

## Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `POSTGRES_HOST` | `127.0.0.1` | хост PostgreSQL |
| `POSTGRES_PORT` | `5432` | порт |
| `POSTGRES_USER` | `postgres` | пользователь |
| `POSTGRES_PASSWORD` | `postgres` | пароль |
| `POSTGRES_DB` | `oop_todo_lab4` | имя базы |
| `POSTGRES_POOL_SIZE` | `10` | размер пула соединений |
| `POSTGRES_POOL_TIMEOUT` | `30` | таймаут пула |
| `POSTGRES_ECHO` | `false` | логировать SQL |
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `8000` | адрес uvicorn |
| `AUTO_CREATE_SCHEMA` | `true` | создавать таблицы при старте |

## Тесты

```bash
python -m pytest -q
```

26 тестов в двух наборах:

- `tests/test_domain.py` — чистые unit-тесты агрегата, **без базы данных**:
  инварианты, `progress`, инкапсуляция `items`, `restore`, обработка ошибок.
- `tests/test_api.py` — интеграционные тесты HTTP-слоя в `TestClient` на
  отдельной базе `oop_todo_lab4_test` (создаётся автоматически): CRUD обеих
  сущностей, пагинация, каскадное удаление, корректность `progress` после
  каждой операции, коды 404/422.

## Требования

- Python 3.11+;
- PostgreSQL 15+ (проверено на PostgreSQL 18);
- зависимости из [`requirements.txt`](requirements.txt).

## Связанные репозитории

| Репозиторий | Содержимое |
|---|---|
| `Z_OOP_1` | лабораторная №1 — паттерны проектирования GoF |
| `Z_OOP_2` | лабораторная №2 — CRUD без домена |
| `Z_OOP_3` | лабораторная №3 — вычисляемый `progress` на счётчиках |
| **`Z_OOP_4`** | лабораторная №4 — агрегат и Repository (этот репозиторий) |
