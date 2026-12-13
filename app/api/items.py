"""HTTP-эндпоинты для сущности ``Item``.

Своя ``init_routes`` в отдельном модуле — требование методички.
Элементы доступны только в контексте списка (``/todo-lists/{list_id}/items``),
и любая операция проходит через методы агрегата ``TodoList``: отдельного
репозитория для элементов нет.
"""

from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends, FastAPI, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import install_error_handlers
from app.api.presenters import item_to_response
from app.api.schemas import ItemCreate, ItemResponse, ItemUpdate, MessageResponse
from app.infrastructure.db import get_session
from app.use_cases.todo_lists import (
    CreateItemUseCase,
    DeleteItemUseCase,
    GetTodoListUseCase,
    UpdateItemUseCase,
)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
ListIdPath = Annotated[int, Path(ge=1, description="Идентификатор списка дел")]
ItemIdPath = Annotated[int, Path(ge=1, description="Идентификатор элемента списка")]


class ListItemsEndpoint:
    """GET /todo-lists/{list_id}/items — элементы списка."""

    async def __call__(self, session: SessionDep, list_id: ListIdPath) -> List[ItemResponse]:
        todo_list = await GetTodoListUseCase(session)(list_id)
        return [item_to_response(item) for item in todo_list.items]


class GetItemEndpoint:
    """GET /todo-lists/{list_id}/items/{item_id} — один элемент."""

    async def __call__(
        self, session: SessionDep, list_id: ListIdPath, item_id: ItemIdPath
    ) -> ItemResponse:
        todo_list = await GetTodoListUseCase(session)(list_id)
        return item_to_response(todo_list.get_item(item_id))


class CreateItemEndpoint:
    """POST /todo-lists/{list_id}/items — добавить элемент."""

    async def __call__(
        self, payload: ItemCreate, session: SessionDep, list_id: ListIdPath
    ) -> ItemResponse:
        item = await CreateItemUseCase(session)(
            list_id, payload.name, payload.text, payload.is_done
        )
        return item_to_response(item)


class UpdateItemEndpoint:
    """PATCH /todo-lists/{list_id}/items/{item_id} — частичное изменение."""

    async def __call__(
        self,
        payload: ItemUpdate,
        session: SessionDep,
        list_id: ListIdPath,
        item_id: ItemIdPath,
    ) -> ItemResponse:
        item = await UpdateItemUseCase(session)(
            list_id,
            item_id,
            name=payload.name,
            text=payload.text,
            is_done=payload.is_done,
        )
        return item_to_response(item)


class ReplaceItemEndpoint:
    """PUT /todo-lists/{list_id}/items/{item_id} — полная замена элемента.

    Отличается от PATCH тем, что отсутствующие в теле поля сбрасываются
    к значениям по умолчанию (``text=''``, ``is_done=False``).
    """

    async def __call__(
        self,
        payload: ItemCreate,
        session: SessionDep,
        list_id: ListIdPath,
        item_id: ItemIdPath,
    ) -> ItemResponse:
        item = await UpdateItemUseCase(session)(
            list_id,
            item_id,
            name=payload.name,
            text=payload.text,
            is_done=payload.is_done,
        )
        return item_to_response(item)


class CompleteItemEndpoint:
    """POST /todo-lists/{list_id}/items/{item_id}/complete — отметить выполненным."""

    async def __call__(
        self, session: SessionDep, list_id: ListIdPath, item_id: ItemIdPath
    ) -> ItemResponse:
        item = await UpdateItemUseCase(session)(list_id, item_id, is_done=True)
        return item_to_response(item)


class ReopenItemEndpoint:
    """POST /todo-lists/{list_id}/items/{item_id}/reopen — вернуть в работу."""

    async def __call__(
        self, session: SessionDep, list_id: ListIdPath, item_id: ItemIdPath
    ) -> ItemResponse:
        item = await UpdateItemUseCase(session)(list_id, item_id, is_done=False)
        return item_to_response(item)


class DeleteItemEndpoint:
    """DELETE /todo-lists/{list_id}/items/{item_id} — удалить элемент."""

    async def __call__(
        self, session: SessionDep, list_id: ListIdPath, item_id: ItemIdPath
    ) -> MessageResponse:
        await DeleteItemUseCase(session)(list_id, item_id)
        return MessageResponse(detail=f"Item {item_id} deleted from list {list_id}")


def init_routes(app: FastAPI) -> None:
    """Подключить маршруты сущности ``Item`` к приложению."""
    install_error_handlers(app)

    router = APIRouter(prefix="/todo-lists/{list_id}/items", tags=["Item"])

    router.add_api_route(
        path="",
        endpoint=ListItemsEndpoint(),
        methods=["GET"],
        response_model=List[ItemResponse],
        summary="Элементы списка дел",
    )
    router.add_api_route(
        path="",
        endpoint=CreateItemEndpoint(),
        methods=["POST"],
        response_model=ItemResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Добавить элемент в список",
    )
    router.add_api_route(
        path="/{item_id}",
        endpoint=GetItemEndpoint(),
        methods=["GET"],
        response_model=ItemResponse,
        summary="Получить элемент",
    )
    router.add_api_route(
        path="/{item_id}",
        endpoint=UpdateItemEndpoint(),
        methods=["PATCH"],
        response_model=ItemResponse,
        summary="Изменить элемент",
    )
    router.add_api_route(
        path="/{item_id}",
        endpoint=ReplaceItemEndpoint(),
        methods=["PUT"],
        response_model=ItemResponse,
        summary="Заменить элемент",
    )
    router.add_api_route(
        path="/{item_id}/complete",
        endpoint=CompleteItemEndpoint(),
        methods=["POST"],
        response_model=ItemResponse,
        summary="Отметить элемент выполненным",
    )
    router.add_api_route(
        path="/{item_id}/reopen",
        endpoint=ReopenItemEndpoint(),
        methods=["POST"],
        response_model=ItemResponse,
        summary="Снять отметку о выполнении",
    )
    router.add_api_route(
        path="/{item_id}",
        endpoint=DeleteItemEndpoint(),
        methods=["DELETE"],
        response_model=MessageResponse,
        summary="Удалить элемент",
    )

    app.include_router(router)
