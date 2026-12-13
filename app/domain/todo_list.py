"""Агрегат ``TodoList`` (лабораторные работы №3 и №4).

Агрегат — это «граница согласованности»: единственный способ изменить
элементы списка — вызвать метод агрегата. Благодаря этому инварианты
(например, «progress = done / total») выполняются всегда, а не «когда-нибудь
потом в базе».

Класс НИКАК не связан с БД: он не знает про SQLAlchemy, сессии и таблицы.
Сохранением занимается ``TodoListRepository``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterator, Sequence

from app.domain.errors import (
    AggregateInvariantError,
    TodoItemNotFound,
    ValidationError,
)
from app.domain.todo_item import NAME_MAX_LENGTH, TodoItem

LIST_NAME_MAX_LENGTH = 200


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class TodoList:
    """Список дел — корень агрегата, внутри которого живут ``TodoItem``.

    Attributes:
        id: Первичный ключ списка. ``None`` — ещё не сохранён.
        name: Название списка.
        _items: Внутренний список элементов (инкапсулирован).
        _removed_item_ids: id элементов, удалённых в этой сессии изменений.
            Нужны репозиторию, чтобы удалить соответствующие строки в БД.
    """

    id: int | None = None
    name: str = ""
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)
    _items: list[TodoItem] = field(default_factory=list, repr=False)
    _removed_item_ids: set[int] = field(default_factory=set, repr=False)

    def __post_init__(self) -> None:
        self.rename(self.name)

    # ------------------------------------------------------------------
    # Чтение состояния (только чтение — менять Items снаружи нельзя)
    # ------------------------------------------------------------------

    @property
    def items(self) -> tuple[TodoItem, ...]:
        """Копия списка элементов.

        Возвращается именно копия (tuple), чтобы код снаружи не мог сделать
        ``todo_list.items.append(...)`` и обойти инварианты агрегата.
        Сами объекты ``TodoItem`` — те же, поэтому их поля читать можно.
        """
        return tuple(self._items)

    @property
    def total_count(self) -> int:
        """Общее количество элементов."""
        return len(self._items)

    @property
    def done_count(self) -> int:
        """Количество выполненных элементов."""
        return sum(1 for item in self._items if item.is_done)

    @property
    def progress(self) -> float:
        """Прогресс выполнения в процентах (0..100), два знака после запятой.

        Хранится в БД НЕ процентом, а парой чисел ``done_count`` / ``total_count``,
        а процент вычисляется на лету — см. лабораторную работу №3.
        """
        if not self._items:
            return 0.0
        raw = Decimal(self.done_count) * Decimal(100) / Decimal(self.total_count)
        return float(raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    @property
    def is_new(self) -> bool:
        return self.id is None

    def get_item(self, item_id: int) -> TodoItem:
        """Найти элемент по id или бросить ``TodoItemNotFound``."""
        for item in self._items:
            if item.id == item_id:
                return item
        raise TodoItemNotFound(item_id)

    # ------------------------------------------------------------------
    # Изменение состояния — единственный легальный путь
    # ------------------------------------------------------------------

    def rename(self, name: str) -> None:
        """Переименовать список."""
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationError("TodoList name cannot be empty")
        if len(cleaned) > LIST_NAME_MAX_LENGTH:
            raise ValidationError(
                f"TodoList name is too long: {len(cleaned)} > {LIST_NAME_MAX_LENGTH} characters"
            )
        self.name = cleaned
        self._touch()

    def add_item(self, name: str, text: str = "", *, is_done: bool = False) -> TodoItem:
        """Добавить элемент в список и вернуть его.

        Элемент создаётся внутри агрегата — снаружи нельзя вставить
        «готовый» объект, иначе можно было бы подсунуть элемент из другого
        списка или с уже проставленным id.
        """
        item = TodoItem(name=name, text=text)
        if is_done:
            item.is_done = True
        self._items.append(item)
        self._touch()
        return item

    def update_item(
        self,
        item_id: int,
        *,
        name: str | None = None,
        text: str | None = None,
        is_done: bool | None = None,
    ) -> TodoItem:
        """Изменить элемент: имя, текст и/или статус выполнения.

        Любое изменение автоматически пересчитывает ``progress``,
        потому что он вычисляется из состояния элементов.
        """
        item = self.get_item(item_id)
        if name is not None:
            item.rename(name)
        if text is not None:
            item.change_text(text)
        if is_done is not None:
            if is_done:
                item.mark_done()
            else:
                item.mark_undone()
        self._touch()
        return item

    def mark_done(self, item_id: int) -> None:
        """Отметить элемент выполненным."""
        self.update_item(item_id, is_done=True)

    def mark_undone(self, item_id: int) -> None:
        """Снять отметку о выполнении."""
        self.update_item(item_id, is_done=False)

    def remove_item(self, item_id: int) -> None:
        """Удалить элемент из списка."""
        item = self.get_item(item_id)
        if item.id is not None:
            self._removed_item_ids.add(item.id)
        self._items.remove(item)
        self._touch()

    def clear_items(self) -> None:
        """Удалить все элементы списка."""
        for item in self._items:
            if item.id is not None:
                self._removed_item_ids.add(item.id)
        self._items.clear()
        self._touch()

    # ------------------------------------------------------------------
    # Служебные методы для репозитория
    # ------------------------------------------------------------------

    @classmethod
    def restore(cls, *, id: int, name: str, items: Sequence[TodoItem], created_at: datetime | None = None, updated_at: datetime | None = None) -> "TodoList":
        """Восстановить агрегат из БД, минуя валидацию пользовательского ввода.

        Используется ТОЛЬКО репозиторием: данные уже провалидированы при
        записи, повторная валидация здесь не нужна и только замедляет работу.
        """
        obj = cls.__new__(cls)
        obj.id = id
        obj.name = name
        obj.created_at = created_at or _utcnow()
        obj.updated_at = updated_at or obj.created_at
        obj._items = list(items)
        obj._removed_item_ids = set()
        return obj

    @property
    def removed_item_ids(self) -> frozenset[int]:
        """id элементов, удалённых через методы агрегата (для репозитория)."""
        return frozenset(self._removed_item_ids)

    def pop_removed_item_ids(self) -> set[int]:
        """Забрать и очистить список удалённых id (после успешного save)."""
        removed = set(self._removed_item_ids)
        self._removed_item_ids.clear()
        return removed

    def _touch(self) -> None:
        self.updated_at = _utcnow()

    # ------------------------------------------------------------------

    def __iter__(self) -> Iterator[TodoItem]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self._items)

    def __repr__(self) -> str:  # pragma: no cover - отладочный вывод
        return (
            f"TodoList(id={self.id!r}, name={self.name!r}, "
            f"items={len(self._items)}, progress={self.progress}%)"
        )
