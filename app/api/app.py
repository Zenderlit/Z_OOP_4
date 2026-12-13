"""Сборка приложения FastAPI (bootstrap).

Требование методички: ``init_routes`` у каждой сущности своя и в разных
модулях — ``app.api.todo_lists.init_routes`` и ``app.api.items.init_routes``.
Здесь они просто вызываются.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import items as items_api
from app.api import todo_lists as todo_lists_api
from app.config import Settings, get_settings
from app.infrastructure.db import check_connection, dispose_engine, init_schema

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Создать и настроить приложение."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        )
        logger.info("Подключение к БД: %s", settings.safe_dsn)
        if settings.auto_create_schema:
            await init_schema()
        try:
            version = await check_connection()
            logger.info("PostgreSQL: %s", version.split(",")[0])
        except Exception:
            logger.exception("Не удалось подключиться к PostgreSQL")
            raise
        yield
        await dispose_engine()

    app = FastAPI(
        title=settings.app_name,
        description=(
            "Учебное приложение «Списки дел».\n\n"
            "Лабораторная работа №4 — агрегат ``TodoList`` и слой Repository.\n\n"
            "Бизнес-инварианты (счётчики ``done_count``/``total_count``, "
            "вычисляемый ``progress``) живут в доменном агрегате и не "
            "зависят от SQLAlchemy; маппинг ORM ↔ домен выполняет Mapper, "
            "а доступ к БД — репозиторий поверх Unit of Work.\n\n"
            "Все параметры подключения к PostgreSQL берутся из ENV."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["Service"], summary="Проверка живости")
    async def health() -> dict[str, str]:
        version = await check_connection()
        return {"status": "ok", "database": version.split(",")[0]}

    todo_lists_api.init_routes(app)  # маршруты TodoList
    items_api.init_routes(app)       # маршруты Item

    return app
