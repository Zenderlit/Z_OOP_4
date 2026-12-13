"""Use case'ы (слой приложения).

Каждый сценарий следует одному и тому же канону из методички
(лабораторная работа №4):

1. получить агрегат через ``Repository``;
2. вызвать у него соответствующий метод (вся бизнес-логика — там);
3. сохранить обновлённую версию через тот же ``Repository``.
"""

from app.use_cases.todo_lists import (
    CreateItemUseCase,
    CreateTodoListUseCase,
    DeleteItemUseCase,
    DeleteTodoListUseCase,
    GetTodoListUseCase,
    ListTodoListsUseCase,
    UpdateItemUseCase,
    UpdateTodoListUseCase,
)

__all__ = [
    "CreateItemUseCase",
    "CreateTodoListUseCase",
    "DeleteItemUseCase",
    "DeleteTodoListUseCase",
    "GetTodoListUseCase",
    "ListTodoListsUseCase",
    "UpdateItemUseCase",
    "UpdateTodoListUseCase",
]
