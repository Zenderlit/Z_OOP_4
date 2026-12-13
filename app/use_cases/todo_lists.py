"""Сценарии работы со списками дел и их элементами.

Здесь видно, что HTTP-слой не трогает элементы напрямую: он просит
use case выполнить операцию, а тот загружает агрегат, вызывает метод
агрегата и сохраняет результат.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.errors import TodoListNotFound
from app.domain.todo_list import TodoList
from app.infrastructure.message_bus import MessageBus, bus as default_bus
from app.repositories.base import TodoListRepository
from app.repositories.todo_list_repository import SqlAlchemyTodoListRepository

logger = logging.getLogger(__name__)


class BaseUseCase:
    """Общая обвязка: репозиторий, транзакция, публикация событий."""

    def __init__(
        self,
        session: AsyncSession,
        repository: TodoListRepository | None = None,
        message_bus: MessageBus | None = None,
    ) -> None:
        self._session = session
        self._repo = repository or SqlAlchemyTodoListRepository(session)
        self._bus = message_bus or default_bus

    @property
    def repository(self) -> TodoListRepository:
        return self._repo

    async def _load(self, list_id: int) -> TodoList:
        todo_list = await self._repo.get_by_id(list_id)
        if todo_list is None:
            raise TodoListNotFound(list_id)
        return todo_list

    async def _commit(self) -> None:
        await self._session.commit()

    async def _publish(self, topic: str, payload: dict[str, Any]) -> None:
        """Опубликовать доменное событие, не роняя операцию из-за подписчика."""
        try:
            await self._bus.publish(topic, payload)
        except Exception:  # noqa: BLE001 - события не должны ломать бизнес-операцию
            logger.exception("Не удалось опубликовать событие %s", topic)


# ----------------------------------------------------------------------
# Списки
# ----------------------------------------------------------------------


class ListTodoListsUseCase(BaseUseCase):
    """GET /todo-lists — постраничный список агрегатов."""

    async def __call__(self, *, limit: int = 100, offset: int = 0) -> list[TodoList]:
        return await self._repo.get_all(limit=limit, offset=offset)


class GetTodoListUseCase(BaseUseCase):
    """GET /todo-lists/{id} — один агрегат целиком."""

    async def __call__(self, list_id: int) -> TodoList:
        return await self._load(list_id)


class CreateTodoListUseCase(BaseUseCase):
    """POST /todo-lists — создать список."""

    async def __call__(self, name: str, items: list[dict[str, Any]] | None = None) -> TodoList:
        todo_list = TodoList(name=name)
        for payload in items or []:
            todo_list.add_item(
                payload["name"],
                payload.get("text", ""),
                is_done=bool(payload.get("is_done", False)),
            )

        todo_list = await self._repo.save(todo_list)
        await self._commit()
        await self._publish(
            "todo.list.created",
            {"list_id": todo_list.id, "name": todo_list.name},
        )
        return todo_list


class UpdateTodoListUseCase(BaseUseCase):
    """PATCH/PUT /todo-lists/{id} — переименовать список."""

    async def __call__(self, list_id: int, name: str | None = None) -> TodoList:
        todo_list = await self._load(list_id)
        if name is not None:
            todo_list.rename(name)  # валидация живёт в агрегате
        todo_list = await self._repo.save(todo_list)
        await self._commit()
        await self._publish(
            "todo.list.updated",
            {"list_id": todo_list.id, "name": todo_list.name},
        )
        return todo_list


class DeleteTodoListUseCase(BaseUseCase):
    """DELETE /todo-lists/{id} — удалить список вместе с элементами."""

    async def __call__(self, list_id: int) -> None:
        if not await self._repo.exists(list_id):
            raise TodoListNotFound(list_id)
        await self._repo.delete(list_id)
        await self._commit()
        await self._publish("todo.list.deleted", {"list_id": list_id})


# ----------------------------------------------------------------------
# Элементы (работают через агрегат!)
# ----------------------------------------------------------------------


class CreateItemUseCase(BaseUseCase):
    """POST /todo-lists/{id}/items — добавить элемент."""

    async def __call__(
        self, list_id: int, name: str, text: str = "", is_done: bool = False
    ):
        todo_list = await self._load(list_id)

        item = todo_list.add_item(name, text, is_done=is_done)  # 2. метод агрегата

        todo_list = await self._repo.save(todo_list)  # 3. сохранить агрегат
        await self._commit()

        saved_item = todo_list.items[-1]
        await self._publish(
            "todo.item.added",
            {
                "list_id": todo_list.id,
                "item_id": saved_item.id,
                "name": saved_item.name,
                "total_count": todo_list.total_count,
                "done_count": todo_list.done_count,
                "progress": todo_list.progress,
            },
        )
        return saved_item


class UpdateItemUseCase(BaseUseCase):
    """PUT/PATCH /todo-lists/{id}/items/{item_id} — изменить элемент."""

    async def __call__(
        self,
        list_id: int,
        item_id: int,
        *,
        name: str | None = None,
        text: str | None = None,
        is_done: bool | None = None,
    ):
        todo_list = await self._load(list_id)

        item = todo_list.update_item(  # 2. метод агрегата
            item_id, name=name, text=text, is_done=is_done
        )

        todo_list = await self._repo.save(todo_list)  # 3. сохранить агрегат
        await self._commit()

        topic = "todo.item.updated"
        if is_done is True:
            topic = "todo.item.completed"
        elif is_done is False:
            topic = "todo.item.reopened"

        await self._publish(
            topic,
            {
                "list_id": todo_list.id,
                "item_id": item.id,
                "is_done": item.is_done,
                "total_count": todo_list.total_count,
                "done_count": todo_list.done_count,
                "progress": todo_list.progress,
            },
        )
        return item


class DeleteItemUseCase(BaseUseCase):
    """DELETE /todo-lists/{id}/items/{item_id} — удалить элемент."""

    async def __call__(self, list_id: int, item_id: int) -> None:
        todo_list = await self._load(list_id)
        todo_list.remove_item(item_id)            # 2. метод агрегата
        todo_list = await self._repo.save(todo_list)  # 3. сохранить агрегат
        await self._commit()
        await self._publish(
            "todo.item.deleted",
            {
                "list_id": todo_list.id,
                "item_id": item_id,
                "total_count": todo_list.total_count,
                "done_count": todo_list.done_count,
                "progress": todo_list.progress,
            },
        )
