"""Абстрактные репозитории (порты в терминах «луковой» архитектуры).

Домен и use case'ы зависят от ЭТИХ интерфейсов, а не от SQLAlchemy.
Благодаря этому агрегат можно тестировать с in-memory реализацией.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.todo_list import TodoList


class TodoListRepository(ABC):
    """Репозиторий агрегатов ``TodoList``.

    Ключевая идея лабораторной работы №4: репозиторий возвращает и
    сохраняет ЦЕЛЫЙ агрегат вместе с его элементами. Отдельного репозитория
    для ``TodoItem`` нет — элементы меняются только через агрегат.
    """

    @abstractmethod
    async def get_by_id(self, list_id: int) -> TodoList | None:
        """Загрузить агрегат по id (со всеми элементами) или ``None``."""

    @abstractmethod
    async def get_all(self, *, limit: int = 100, offset: int = 0) -> list[TodoList]:
        """Загрузить страницу агрегатов."""

    @abstractmethod
    async def save(self, todo_list: TodoList) -> TodoList:
        """Сохранить агрегат: вставить новый или обновить существующий.

        Реализация обязана синхронизировать элементы (вставка/обновление/
        удаление) и пересчитать счётчики ``done_count`` / ``total_count``.
        """

    @abstractmethod
    async def delete(self, list_id: int) -> bool:
        """Удалить агрегат. Возвращает ``True``, если строка существовала."""

    @abstractmethod
    async def exists(self, list_id: int) -> bool:
        """Существует ли список с таким id."""
