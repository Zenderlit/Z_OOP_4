"""Модели SQLAlchemy 2.0 (слой «инфраструктура»).

В таблицах хранится ТОЛЬКО состояние. Никакой бизнес-логики здесь нет:
все правила живут в агрегате ``app.domain.todo_list.TodoList``.

Обратите внимание на ``TodoListRow.done_count`` / ``TodoListRow.total_count``
(лабораторная работа №3): в БД лежат два счётчика, а не процент. Процент
вычисляется агрегатом на лету.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Базовый класс декларативных моделей."""


class TodoListRow(Base):
    """Таблица ``todo_lists``."""

    __tablename__ = "todo_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    # --- Счётчики (лабораторная работа №3) ---------------------------------
    # Храним НЕ процент, а два числа: сколько выполнено и сколько всего.
    # Инвариант: 0 <= done_count <= total_count.
    done_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    items: Mapped[list["TodoItemRow"]] = relationship(
        back_populates="todo_list",
        cascade="all, delete-orphan",
        order_by="TodoItemRow.position",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint("total_count >= 0", name="ck_todo_lists_total_count_non_negative"),
        CheckConstraint("done_count >= 0", name="ck_todo_lists_done_count_non_negative"),
        CheckConstraint("done_count <= total_count", name="ck_todo_lists_done_le_total"),
        Index("ix_todo_lists_name", "name"),
    )


class TodoItemRow(Base):
    """Таблица ``todo_items``."""

    __tablename__ = "todo_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    todo_list_id: Mapped[int] = mapped_column(
        ForeignKey("todo_lists.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    is_done: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # Порядок элемента внутри списка — чтобы выдача API была детерминированной.
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    todo_list: Mapped[TodoListRow] = relationship(back_populates="items")

    __table_args__ = (
        Index("ix_todo_items_todo_list_id", "todo_list_id"),
        Index("ix_todo_items_todo_list_id_is_done", "todo_list_id", "is_done"),
    )
