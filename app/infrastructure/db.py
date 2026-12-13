"""Подключение к PostgreSQL: асинхронный движок и фабрика сессий.

Все параметры подключения приходят из ``app.config.Settings`` (то есть из ENV).
"""

from __future__ import annotations

import logging
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import Settings, get_settings
from app.infrastructure.models import Base

logger = logging.getLogger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def create_engine(settings: Settings | None = None) -> AsyncEngine:
    """Создать новый асинхронный движок SQLAlchemy."""
    settings = settings or get_settings()
    return create_async_engine(
        settings.database_dsn,
        echo=settings.postgres_echo,
        pool_size=settings.postgres_pool_size,
        pool_timeout=settings.postgres_pool_timeout,
        pool_pre_ping=True,
        future=True,
    )


def get_engine() -> AsyncEngine:
    """Лениво создать (и переиспользовать) движок процесса."""
    global _engine
    if _engine is None:
        _engine = create_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Лениво создать фабрику сессий."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI-зависимость: сессия на один HTTP-запрос.

    Транзакцию открывает и коммитит сам use case — так граница транзакции
    совпадает с границей бизнес-операции, а не с границей запроса.
    """
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def init_schema(engine: AsyncEngine | None = None) -> None:
    """Создать таблицы, если их нет.

    Для лабораторных удобно: приложение поднимается «с нуля».
    В продакшене схему накатывают миграциями — см. ``scripts/schema.sql``.
    """
    engine = engine or get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Схема БД готова")


async def dispose_engine() -> None:
    """Закрыть пул соединений (вызывается при остановке приложения)."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


async def check_connection(engine: AsyncEngine | None = None) -> str:
    """Проверить соединение и вернуть версию сервера PostgreSQL."""
    from sqlalchemy import text

    engine = engine or get_engine()
    async with engine.connect() as conn:
        result = await conn.execute(text("select version()"))
        return str(result.scalar_one())
