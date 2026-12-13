"""Шина доменных сообщений (in-process, asyncio).

Используется, чтобы развязать побочные реакции (аудит, пересчёт прогресса,
внешние уведомления) от основной бизнес-операции. Реализация намеренно
простая: подписчики хранятся в словаре, публикация — ``await`` по каждому.

Ошибки обработчиков изолированы: падение одного не мешает остальным.
"""

from __future__ import annotations

import asyncio
import fnmatch
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

logger = logging.getLogger(__name__)

AsyncHandler = Callable[["DomainEvent"], Awaitable[None]]
SyncHandler = Callable[["DomainEvent"], None]
Handler = AsyncHandler | SyncHandler


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Доменное событие: имя + полезная нагрузка."""

    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.topic}{self.payload}"


class MessageBus:
    """Простая шина сообщений с поддержкой wildcard-топиков."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = {}

    # --- Подписка ---------------------------------------------------------

    def subscribe(self, topic: str, handler: Handler) -> None:
        """Подписать обработчик на топик. Топик может содержать ``*``."""
        self._handlers.setdefault(topic, []).append(handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        handlers = self._handlers.get(topic, [])
        if handler in handlers:
            handlers.remove(handler)
        if not handlers:
            self._handlers.pop(topic, None)

    def handler(self, topic: str) -> Callable[[Handler], Handler]:
        """Декоратор-подписка::

        @bus.handler("todo.item.*")
        async def on_item(event: DomainEvent) -> None: ...
        """

        def decorator(func: Handler) -> Handler:
            self.subscribe(topic, func)
            return func

        return decorator

    # --- Публикация -------------------------------------------------------

    def handlers_for(self, topic: str) -> list[Handler]:
        """Все обработчики, подходящие под топик (точное совпадение или glob)."""
        matched: list[Handler] = []
        for pattern, handlers in self._handlers.items():
            if pattern == topic or fnmatch.fnmatchcase(topic, pattern):
                matched.extend(handlers)
        return matched

    async def publish(self, topic: str, payload: dict[str, Any] | None = None) -> list[Exception]:
        """Опубликовать событие. Возвращает список ошибок обработчиков."""
        event = DomainEvent(topic=topic, payload=payload or {})
        errors: list[Exception] = []
        for handler in self.handlers_for(topic):
            try:
                result = handler(event)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as exc:  # noqa: BLE001 - изоляция ошибок подписчиков
                logger.exception("Обработчик %r упал на событии %s", handler, topic)
                errors.append(exc)
        return errors

    def clear(self) -> None:
        self._handlers.clear()


# Глобальная шина приложения (для лабораторных достаточно одной на процесс).
bus = MessageBus()

__all__ = ["DomainEvent", "MessageBus", "bus"]
