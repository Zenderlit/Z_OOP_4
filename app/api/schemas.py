"""Схемы HTTP-API (Pydantic v2).

Здесь важно разделение (лабораторная работа №3):

* ``TodoListResponse`` содержит ``progress`` — вычисляемый процент.
* В БД ``progress`` НЕ хранится: там лежат ``done_count`` и ``total_count``.

Схемы не являются доменными объектами: агрегат остаётся «чистым» Python-классом.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.todo_item import NAME_MAX_LENGTH as ITEM_NAME_MAX_LENGTH
from app.domain.todo_item import TEXT_MAX_LENGTH
from app.domain.todo_list import LIST_NAME_MAX_LENGTH


class ApiModel(BaseModel):
    """Базовая схема: запрещаем лишние поля и строки-пробелы."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ----------------------------------------------------------------------
# Элементы
# ----------------------------------------------------------------------


class ItemCreate(ApiModel):
    name: Annotated[str, Field(min_length=1, max_length=ITEM_NAME_MAX_LENGTH)]
    text: Annotated[str, Field(max_length=TEXT_MAX_LENGTH)] = ""
    is_done: bool = False


class ItemUpdate(ApiModel):
    """Все поля опциональны: PATCH меняет только присланные значения."""

    name: Annotated[Optional[str], Field(default=None, max_length=ITEM_NAME_MAX_LENGTH)] = None
    text: Annotated[Optional[str], Field(default=None, max_length=TEXT_MAX_LENGTH)] = None
    is_done: Optional[bool] = None


class ItemResponse(BaseModel):
    id: int
    name: str
    text: str
    is_done: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ----------------------------------------------------------------------
# Списки
# ----------------------------------------------------------------------


class TodoListCreate(ApiModel):
    name: Annotated[str, Field(min_length=1, max_length=LIST_NAME_MAX_LENGTH)]
    items: List[ItemCreate] = Field(default_factory=list)


class TodoListUpdate(ApiModel):
    name: Annotated[Optional[str], Field(default=None, max_length=LIST_NAME_MAX_LENGTH)] = None


class TodoListResponse(BaseModel):
    """HTTP-представление списка дел.

    ``progress`` — процент выполненных элементов, вычисленный агрегатом.
    Клиент получает именно его; в БД хранятся счётчики.
    """

    id: int
    name: str
    progress: Annotated[float, Field(ge=0, le=100, description="Процент выполнения, %")]
    done_count: int = Field(ge=0, description="Сколько элементов выполнено")
    total_count: int = Field(ge=0, description="Сколько всего элементов")
    items: List[ItemResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @field_validator("progress")
    @classmethod
    def _round_progress(cls, value: float) -> float:
        return round(value, 2)


class TodoListBrief(BaseModel):
    """Короткое представление для постраничного списка (без элементов)."""

    id: int
    name: str
    progress: float
    done_count: int
    total_count: int
    created_at: datetime
    updated_at: datetime


class TodoListPage(BaseModel):
    """Страница результатов."""

    items: List[TodoListBrief]
    limit: int
    offset: int
    total: int


class MessageResponse(BaseModel):
    """Ответ для операций без тела."""

    detail: str
