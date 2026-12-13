"""Маппинг «строка БД <-> доменный объект».

Мапперы — единственное место, где встречаются SQLAlchemy-модели и агрегат.
"""

from __future__ import annotations

from app.domain.todo_item import TodoItem
from app.domain.todo_list import TodoList
from app.infrastructure.models import TodoItemRow, TodoListRow


def item_to_domain(row: TodoItemRow) -> TodoItem:
    """Строка ``todo_items`` -> сущность ``TodoItem``."""
    return TodoItem(
        id=row.id,
        name=row.name,
        text=row.text,
        is_done=row.is_done,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_to_domain(row: TodoListRow) -> TodoList:
    """Строка ``todo_lists`` (+ элементы) -> агрегат ``TodoList``.

    Счётчики из БД намеренно игнорируются: агрегат считает прогресс сам,
    из фактического состояния элементов. Это защищает от рассинхронизации.
    """
    return TodoList.restore(
        id=row.id,
        name=row.name,
        items=[item_to_domain(item) for item in row.items],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def sync_counters(row: TodoListRow, todo_list: TodoList) -> None:
    """Переписать счётчики в строке БД по фактическому состоянию агрегата.

    Именно здесь выполняется требование лабораторной работы №3: в БД
    хранятся ``done_count`` и ``total_count``, а процент считается в API.
    """
    row.done_count = todo_list.done_count
    row.total_count = todo_list.total_count
