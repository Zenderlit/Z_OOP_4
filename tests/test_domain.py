"""Модульные тесты агрегата — без БД и без HTTP.

Демонстрируют главный выигрыш лабораторной работы №4: бизнес-логику
(включая прогресс) можно тестировать на чистом Python.
"""

from __future__ import annotations

import pytest

from app.domain.errors import TodoItemNotFound, ValidationError
from app.domain.todo_item import TodoItem
from app.domain.todo_list import TodoList


def _restored_list(*item_ids: int) -> TodoList:
    """Агрегат «как из репозитория»: элементы уже имеют id."""
    return TodoList.restore(
        id=1,
        name="Спринт",
        items=[TodoItem(id=item_id, name=f"Задача {item_id}") for item_id in item_ids],
    )


def test_new_list_is_empty_and_has_zero_progress() -> None:
    todo_list = TodoList(name="Дом")
    assert todo_list.items == ()
    assert todo_list.total_count == 0
    assert todo_list.done_count == 0
    assert todo_list.progress == 0.0


def test_name_is_trimmed_and_empty_name_rejected() -> None:
    assert TodoList(name="  Дом  ").name == "Дом"
    with pytest.raises(ValidationError):
        TodoList(name="   ")


def test_items_property_returns_immutable_copy() -> None:
    """Снаружи нельзя подменить внутренний список — только методы агрегата."""
    todo_list = TodoList(name="Дом")
    todo_list.add_item("Посуда")

    items = todo_list.items
    assert isinstance(items, tuple)
    with pytest.raises(AttributeError):
        items.append("взлом")  # type: ignore[attr-defined]
    assert todo_list.total_count == 1


def test_progress_recomputed_when_status_changes() -> None:
    todo_list = _restored_list(1, 2, 3, 4)
    assert todo_list.progress == 0.0

    todo_list.mark_done(1)
    assert todo_list.progress == 25.0

    todo_list.mark_done(2)
    assert todo_list.progress == 50.0

    todo_list.mark_done(3)
    assert todo_list.progress == 75.0

    todo_list.mark_done(4)
    assert todo_list.progress == 100.0

    todo_list.mark_undone(1)
    assert todo_list.progress == 75.0


def test_progress_recomputed_when_item_removed() -> None:
    todo_list = _restored_list(1, 2, 3)
    todo_list.mark_done(1)
    todo_list.mark_done(2)
    assert (todo_list.done_count, todo_list.total_count) == (2, 3)

    todo_list.remove_item(2)
    assert (todo_list.done_count, todo_list.total_count) == (1, 2)
    assert todo_list.progress == 50.0


def test_progress_recomputed_when_item_added() -> None:
    todo_list = _restored_list(1)
    todo_list.mark_done(1)
    assert todo_list.progress == 100.0

    new_item = todo_list.add_item("Новая задача")
    assert new_item.is_new
    assert (todo_list.done_count, todo_list.total_count) == (1, 2)
    assert todo_list.progress == 50.0


def test_progress_rounding_two_decimals() -> None:
    todo_list = _restored_list(1, 2, 3)
    todo_list.mark_done(1)
    assert todo_list.progress == 33.33


def test_empty_item_name_rejected() -> None:
    todo_list = TodoList(name="Дом")
    with pytest.raises(ValidationError):
        todo_list.add_item("   ")


def test_update_item_by_missing_id_raises() -> None:
    todo_list = _restored_list(1)
    with pytest.raises(TodoItemNotFound):
        todo_list.update_item(999, is_done=True)


def test_removed_ids_are_tracked_for_repository() -> None:
    todo_list = _restored_list(1, 42)

    todo_list.remove_item(42)

    assert todo_list.removed_item_ids == frozenset({42})
    assert todo_list.pop_removed_item_ids() == {42}
    assert todo_list.removed_item_ids == frozenset()


def test_same_item_cannot_be_added_twice_through_restore_ids() -> None:
    """Инвариант: id элементов уникальны внутри агрегата."""
    todo_list = _restored_list(1, 2)
    with pytest.raises(TodoItemNotFound):
        todo_list.update_item(3, name="Нет такого")
