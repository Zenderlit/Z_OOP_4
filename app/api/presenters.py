"""Преобразование доменных объектов в HTTP-схемы."""

from __future__ import annotations

from app.api.schemas import ItemResponse, TodoListBrief, TodoListResponse
from app.domain.todo_item import TodoItem
from app.domain.todo_list import TodoList


def item_to_response(item: TodoItem) -> ItemResponse:
    return ItemResponse(
        id=item.id,  # type: ignore[arg-type]
        name=item.name,
        text=item.text,
        is_done=item.is_done,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def list_to_response(todo_list: TodoList, *, include_items: bool = True) -> TodoListResponse:
    """Собрать HTTP-ответ из агрегата, добавив вычисляемый ``progress``."""
    return TodoListResponse(
        id=todo_list.id,  # type: ignore[arg-type]
        name=todo_list.name,
        progress=todo_list.progress,
        done_count=todo_list.done_count,
        total_count=todo_list.total_count,
        items=[item_to_response(item) for item in todo_list.items] if include_items else [],
        created_at=todo_list.created_at,
        updated_at=todo_list.updated_at,
    )


def list_to_brief(todo_list: TodoList) -> TodoListBrief:
    return TodoListBrief(
        id=todo_list.id,  # type: ignore[arg-type]
        name=todo_list.name,
        progress=todo_list.progress,
        done_count=todo_list.done_count,
        total_count=todo_list.total_count,
        created_at=todo_list.created_at,
        updated_at=todo_list.updated_at,
    )
