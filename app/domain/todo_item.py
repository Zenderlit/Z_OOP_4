"""Сущность ``TodoItem`` — элемент списка дел.

Важное отличие от «таблицы»: у сущности НЕТ поля ``todo_list_id``.
Элемент не знает о своём родителе: он принадлежит агрегату ``TodoList``,
и снаружи доступен только через методы агрегата (лабораторная работа №4).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.domain.errors import ValidationError

NAME_MAX_LENGTH = 200
TEXT_MAX_LENGTH = 5000


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class TodoItem:
    """Элемент списка дел.

    Attributes:
        id: Первичный ключ. ``None`` — элемент ещё не сохранён в БД.
        name: Короткое название элемента (обязательное, непустое).
        text: Подробное описание (может быть пустым).
        is_done: Признак выполнения.
        created_at: Момент создания (UTC).
        updated_at: Момент последнего изменения (UTC).
    """

    id: int | None = None
    name: str = ""
    text: str = ""
    is_done: bool = False
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def __post_init__(self) -> None:
        # Валидация выполняется и при создании через конструктор, и при
        # изменении через методы агрегата (там вызываются те же сеттеры).
        self.rename(self.name)
        self.change_text(self.text)

    # --- Поведение сущности -------------------------------------------------

    def rename(self, name: str) -> None:
        """Изменить название элемента."""
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationError("Item name cannot be empty")
        if len(cleaned) > NAME_MAX_LENGTH:
            raise ValidationError(
                f"Item name is too long: {len(cleaned)} > {NAME_MAX_LENGTH} characters"
            )
        self.name = cleaned
        self._touch()

    def change_text(self, text: str) -> None:
        """Изменить описание элемента."""
        cleaned = text or ""
        if len(cleaned) > TEXT_MAX_LENGTH:
            raise ValidationError(
                f"Item text is too long: {len(cleaned)} > {TEXT_MAX_LENGTH} characters"
            )
        self.text = cleaned
        self._touch()

    def mark_done(self) -> None:
        """Отметить элемент выполненным."""
        self.is_done = True
        self._touch()

    def mark_undone(self) -> None:
        """Снять отметку о выполнении."""
        self.is_done = False
        self._touch()

    @property
    def is_new(self) -> bool:
        """Элемент ещё не сохранялся в БД."""
        return self.id is None

    def _touch(self) -> None:
        self.updated_at = _utcnow()

    def __repr__(self) -> str:  # pragma: no cover - отладочный вывод
        state = "done" if self.is_done else "open"
        return f"TodoItem(id={self.id!r}, name={self.name!r}, {state})"
