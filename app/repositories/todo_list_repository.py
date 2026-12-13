"""Реализация ``TodoListRepository`` поверх SQLAlchemy 2.0 + asyncpg.

Репозиторий работает с агрегатом целиком:

* ``get_by_id``  — одна (или две) выборки, собирающие агрегат;
* ``save``       — синхронизация элементов (insert/update/delete) и
                   пересчёт счётчиков ``done_count`` / ``total_count``.

Репозиторий НЕ содержит бизнес-правил: он только перекладывает состояние
между БД и агрегатом.
"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.todo_list import TodoList
from app.infrastructure.models import TodoItemRow, TodoListRow
from app.repositories.base import TodoListRepository
from app.repositories.mappers import list_to_domain, sync_counters


class SqlAlchemyTodoListRepository(TodoListRepository):
    """Репозиторий списков дел на SQLAlchemy."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Чтение
    # ------------------------------------------------------------------

    async def get_by_id(self, list_id: int) -> TodoList | None:
        stmt = (
            select(TodoListRow)
            .where(TodoListRow.id == list_id)
            .options(selectinload(TodoListRow.items))
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return list_to_domain(row) if row else None

    async def get_all(self, *, limit: int = 100, offset: int = 0) -> list[TodoList]:
        stmt = (
            select(TodoListRow)
            .order_by(TodoListRow.id)
            .limit(limit)
            .offset(offset)
            .options(selectinload(TodoListRow.items))
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [list_to_domain(row) for row in rows]

    async def count(self) -> int:
        stmt = select(func.count()).select_from(TodoListRow)
        return int((await self._session.execute(stmt)).scalar_one())

    async def exists(self, list_id: int) -> bool:
        stmt = select(TodoListRow.id).where(TodoListRow.id == list_id)
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None

    # ------------------------------------------------------------------
    # Запись
    # ------------------------------------------------------------------

    async def save(self, todo_list: TodoList) -> TodoList:
        """Сохранить агрегат.

        Если ``todo_list.id is None`` — создаётся новый список.
        Иначе загружается существующая строка вместе с элементами и
        приводится в соответствие агрегату.
        """
        if todo_list.id is None:
            return await self._insert(todo_list)
        return await self._update(todo_list)

    async def _insert(self, todo_list: TodoList) -> TodoList:
        row = TodoListRow(
            name=todo_list.name,
            created_at=todo_list.created_at,
            updated_at=todo_list.updated_at,
        )
        sync_counters(row, todo_list)

        created: list[TodoItemRow] = []
        for position, item in enumerate(todo_list.items):
            item_row = TodoItemRow(
                name=item.name,
                text=item.text,
                is_done=item.is_done,
                position=position,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
            created.append(item_row)
            row.items.append(item_row)

        self._session.add(row)
        await self._session.flush()

        # Проставляем сгенерированные БД идентификаторы обратно в агрегат,
        # чтобы вызывающий код сразу увидел актуальные id.
        # ВАЖНО: держим ссылки на вставленные строки в локальном списке —
        # обращение к row.items после flush может вызвать ленивую загрузку.
        todo_list.id = row.id
        for item, item_row in zip(todo_list.items, created):
            item.id = item_row.id
        todo_list.pop_removed_item_ids()
        return todo_list

    async def _update(self, todo_list: TodoList) -> TodoList:
        stmt = (
            select(TodoListRow)
            .where(TodoListRow.id == todo_list.id)
            .options(selectinload(TodoListRow.items))
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            # Агрегат изменяли в памяти, а строку успели удалить в БД.
            from app.domain.errors import TodoListNotFound

            raise TodoListNotFound(todo_list.id)  # type: ignore[arg-type]

        row.name = todo_list.name
        row.updated_at = todo_list.updated_at
        sync_counters(row, todo_list)

        existing: dict[int, TodoItemRow] = {item.id: item for item in row.items}
        removed_ids = set(todo_list.pop_removed_item_ids())
        removed_ids |= set(existing) - {item.id for item in todo_list.items if item.id is not None}

        # 1) Удалить элементы, которых больше нет в агрегате.
        if removed_ids:
            await self._session.execute(
                delete(TodoItemRow).where(
                    TodoItemRow.todo_list_id == row.id,
                    TodoItemRow.id.in_(removed_ids),
                )
            )
            for item_id in removed_ids:
                item_row = existing.pop(item_id, None)
                if item_row is not None:
                    row.items.remove(item_row)

        # 2) Обновить существующие элементы / добавить новые.
        for position, item in enumerate(todo_list.items):
            if item.id is not None and item.id in existing:
                item_row = existing[item.id]
                item_row.name = item.name
                item_row.text = item.text
                item_row.is_done = item.is_done
                item_row.position = position
                item_row.updated_at = item.updated_at
            else:
                new_row = TodoItemRow(
                    todo_list_id=row.id,
                    name=item.name,
                    text=item.text,
                    is_done=item.is_done,
                    position=position,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                )
                self._session.add(new_row)
                row.items.append(new_row)
                item.id = None  # id появится после flush, см. ниже

        await self._session.flush()

        # Проставить id новым элементам (по позиции в списке).
        item_rows = {item_row.position: item_row for item_row in row.items}
        for position, item in enumerate(todo_list.items):
            if item.id is None and position in item_rows:
                item.id = item_rows[position].id

        return todo_list

    async def delete(self, list_id: int) -> bool:
        result = await self._session.execute(
            delete(TodoListRow).where(TodoListRow.id == list_id)
        )
        return bool(result.rowcount)


class InMemoryTodoListRepository(TodoListRepository):
    """In-memory реализация — для тестов и демонстрации подмены.

    Показывает главное достоинство порта: use case'ы и агрегат не знают,
    где именно хранятся данные.
    """

    def __init__(self) -> None:
        self._storage: dict[int, TodoList] = {}
        self._next_id = 1

    async def get_by_id(self, list_id: int) -> TodoList | None:
        return self._storage.get(list_id)

    async def get_all(self, *, limit: int = 100, offset: int = 0) -> list[TodoList]:
        values = [self._storage[key] for key in sorted(self._storage)]
        return values[offset : offset + limit]

    async def save(self, todo_list: TodoList) -> TodoList:
        if todo_list.id is None:
            todo_list.id = self._next_id
            self._next_id += 1
        for position, item in enumerate(todo_list.items):
            if item.id is None:
                item.id = todo_list.id * 1000 + position
        self._storage[todo_list.id] = todo_list
        todo_list.pop_removed_item_ids()
        return todo_list

    async def delete(self, list_id: int) -> bool:
        return self._storage.pop(list_id, None) is not None

    async def exists(self, list_id: int) -> bool:
        return list_id in self._storage
