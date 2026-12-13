"""Ошибки предметной области.

Доменные ошибки не знают ничего про HTTP — их переводит в HTTP-коды слой API.
"""

from __future__ import annotations


class DomainError(Exception):
    """Базовая ошибка предметной области."""

    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    """Запрошенный объект не найден."""

    status_code = 404


class TodoListNotFound(NotFoundError):
    """Список дел с указанным id не найден."""

    def __init__(self, list_id: int) -> None:
        super().__init__(f"TodoList with id={list_id} not found")
        self.list_id = list_id


class TodoItemNotFound(NotFoundError):
    """Элемент с указанным id не найден внутри списка."""

    def __init__(self, item_id: int) -> None:
        super().__init__(f"TodoItem with id={item_id} not found in todo list")
        self.item_id = item_id


class ValidationError(DomainError):
    """Нарушено доменное правило (пустое имя, слишком длинный текст и т.п.)."""

    status_code = 422


class AggregateInvariantError(DomainError):
    """Нарушен инвариант агрегата (например, элемент из чужого списка)."""

    status_code = 409
