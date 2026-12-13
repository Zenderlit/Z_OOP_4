"""HTTP-эндпоинты для сущности ``TodoList``.

``init_routes`` этой сущности живёт именно здесь (требование методички:
у каждой сущности своя функция ``init_routes`` в отдельном модуле).

Эндпоинты — вызываемые объекты (классы с ``__call__``), как в примере
из методички, а не «голые» функции.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import install_error_handlers
from app.api.presenters import list_to_brief, list_to_response
from app.api.schemas import (
    MessageResponse,
    TodoListCreate,
    TodoListPage,
    TodoListResponse,
    TodoListUpdate,
)
from app.infrastructure.db import get_session
from app.use_cases.todo_lists import (
    CreateTodoListUseCase,
    DeleteTodoListUseCase,
    GetTodoListUseCase,
    ListTodoListsUseCase,
    UpdateTodoListUseCase,
)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
ListIdPath = Annotated[int, Path(ge=1, description="Идентификатор списка дел")]


class ListTodoListsEndpoint:
    """GET /todo-lists — список списков (краткое представление)."""

    async def __call__(
        self,
        session: SessionDep,
        limit: Annotated[int, Query(ge=1, le=500)] = 100,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> TodoListPage:
        todo_lists = await ListTodoListsUseCase(session)(limit=limit, offset=offset)
        return TodoListPage(
            items=[list_to_brief(todo_list) for todo_list in todo_lists],
            limit=limit,
            offset=offset,
            total=len(todo_lists),
        )


class CreateTodoListEndpoint:
    """POST /todo-lists — создать список (можно сразу с элементами)."""

    async def __call__(self, payload: TodoListCreate, session: SessionDep) -> TodoListResponse:
        use_case = CreateTodoListUseCase(session)
        todo_list = await use_case(
            name=payload.name,
            items=[item.model_dump() for item in payload.items],
        )
        return list_to_response(todo_list)


class GetTodoListEndpoint:
    """GET /todo-lists/{list_id} — список с элементами и progress."""

    async def __call__(self, session: SessionDep, list_id: ListIdPath) -> TodoListResponse:
        todo_list = await GetTodoListUseCase(session)(list_id)
        return list_to_response(todo_list)


class UpdateTodoListEndpoint:
    """PATCH /todo-lists/{list_id} — переименовать список."""

    async def __call__(
        self, payload: TodoListUpdate, session: SessionDep, list_id: ListIdPath
    ) -> TodoListResponse:
        todo_list = await UpdateTodoListUseCase(session)(list_id, name=payload.name)
        return list_to_response(todo_list)


class ReplaceTodoListEndpoint:
    """PUT /todo-lists/{list_id} — идемпотентная замена названия."""

    async def __call__(
        self, payload: TodoListUpdate, session: SessionDep, list_id: ListIdPath
    ) -> TodoListResponse:
        todo_list = await UpdateTodoListUseCase(session)(list_id, name=payload.name)
        return list_to_response(todo_list)


class DeleteTodoListEndpoint:
    """DELETE /todo-lists/{list_id} — удалить список вместе с элементами."""

    async def __call__(self, session: SessionDep, list_id: ListIdPath) -> MessageResponse:
        await DeleteTodoListUseCase(session)(list_id)
        return MessageResponse(detail=f"TodoList {list_id} deleted")


def init_routes(app: FastAPI) -> None:
    """Подключить маршруты сущности ``TodoList`` к приложению."""
    install_error_handlers(app)

    router = APIRouter(prefix="/todo-lists", tags=["TodoList"])

    router.add_api_route(
        path="",
        endpoint=ListTodoListsEndpoint(),
        methods=["GET"],
        response_model=TodoListPage,
        summary="Список списков дел",
    )
    router.add_api_route(
        path="",
        endpoint=CreateTodoListEndpoint(),
        methods=["POST"],
        response_model=TodoListResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Создать список дел",
    )
    router.add_api_route(
        path="/{list_id}",
        endpoint=GetTodoListEndpoint(),
        methods=["GET"],
        response_model=TodoListResponse,
        summary="Получить список дел",
        responses={404: {"description": "Список не найден"}},
    )
    router.add_api_route(
        path="/{list_id}",
        endpoint=UpdateTodoListEndpoint(),
        methods=["PATCH"],
        response_model=TodoListResponse,
        summary="Изменить список дел",
        responses={404: {"description": "Список не найден"}},
    )
    router.add_api_route(
        path="/{list_id}",
        endpoint=ReplaceTodoListEndpoint(),
        methods=["PUT"],
        response_model=TodoListResponse,
        summary="Заменить список дел",
        responses={404: {"description": "Список не найден"}},
    )
    router.add_api_route(
        path="/{list_id}",
        endpoint=DeleteTodoListEndpoint(),
        methods=["DELETE"],
        response_model=MessageResponse,
        summary="Удалить список дел",
        responses={404: {"description": "Список не найден"}},
    )

    app.include_router(router)
