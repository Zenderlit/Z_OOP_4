"""Предметная область (Domain Layer).

Чистый Python: ни FastAPI, ни SQLAlchemy здесь нет и быть не должно.
"""

from app.domain.errors import (
    AggregateInvariantError,
    DomainError,
    NotFoundError,
    TodoItemNotFound,
    TodoListNotFound,
    ValidationError,
)
from app.domain.todo_item import TodoItem
from app.domain.todo_list import TodoList

__all__ = [
    "AggregateInvariantError",
    "DomainError",
    "NotFoundError",
    "TodoItem",
    "TodoItemNotFound",
    "TodoList",
    "TodoListNotFound",
    "ValidationError",
]
