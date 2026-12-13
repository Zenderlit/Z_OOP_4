"""РћР±С‰РёРµ С„РёРєСЃС‚СѓСЂС‹ С‚РµСЃС‚РѕРІ.

РўРµСЃС‚С‹ СЂР°Р±РѕС‚Р°СЋС‚ СЃ РћРўР”Р•Р›Р¬РќРћР™ Р±Р°Р·РѕР№ (``oop_todo_lab4_test``), С‡С‚РѕР±С‹ РЅРµ Р·Р°С‚РёСЂР°С‚СЊ
РґР°РЅРЅС‹Рµ, СЃРѕР·РґР°РЅРЅС‹Рµ СЂСѓРєР°РјРё. РџР°СЂР°РјРµС‚СЂС‹ РїРѕРґРєР»СЋС‡РµРЅРёСЏ Р±РµСЂСѓС‚СЃСЏ РёР· С‚РµС… Р¶Рµ
РЅР°СЃС‚СЂРѕРµРє, С‡С‚Рѕ Рё Сѓ РїСЂРёР»РѕР¶РµРЅРёСЏ (``.env`` / РїРµСЂРµРјРµРЅРЅС‹Рµ РѕРєСЂСѓР¶РµРЅРёСЏ), РЅРѕ РёРјСЏ
Р±Р°Р·С‹ РїСЂРёРЅСѓРґРёС‚РµР»СЊРЅРѕ Р·Р°РјРµРЅСЏРµС‚СЃСЏ РЅР° С‚РµСЃС‚РѕРІРѕРµ.
"""

from __future__ import annotations

import asyncio
import os
from typing import Iterator

import asyncpg
import pytest
from fastapi.testclient import TestClient

TEST_DB = "oop_todo_lab4_test"

# РРјСЏ С‚РµСЃС‚РѕРІРѕР№ Р‘Р” РїРѕРґСЃС‚Р°РІР»СЏРµРј РІ ENV Р”Рћ РёРјРїРѕСЂС‚Р° РїСЂРёР»РѕР¶РµРЅРёСЏ: РЅР°СЃС‚СЂРѕР№РєРё
# РєСЌС€РёСЂСѓСЋС‚СЃСЏ, Рё РїРµСЂРІРѕРµ С‡С‚РµРЅРёРµ РґРѕР»Р¶РЅРѕ СѓРІРёРґРµС‚СЊ СѓР¶Рµ С‚РµСЃС‚РѕРІСѓСЋ Р±Р°Р·Сѓ.
os.environ["POSTGRES_DB"] = TEST_DB
os.environ["AUTO_CREATE_SCHEMA"] = "true"


def _settings():
    from app.config import Settings

    return Settings()


async def _connect(database: str) -> asyncpg.Connection:
    settings = _settings()
    return await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        database=database,
    )


@pytest.fixture(scope="session", autouse=True)
def _create_test_database() -> None:
    """РЎРѕР·РґР°С‚СЊ С‚РµСЃС‚РѕРІСѓСЋ Р‘Р”, РµСЃР»Рё РµС‘ РµС‰С‘ РЅРµС‚."""

    async def _create() -> None:
        conn = await _connect("postgres")
        try:
            exists = await conn.fetchval(
                "select 1 from pg_database where datname = $1", TEST_DB
            )
            if not exists:
                await conn.execute(f'CREATE DATABASE "{TEST_DB}"')
        finally:
            await conn.close()

    asyncio.run(_create())


@pytest.fixture(scope="session")
def client(_create_test_database) -> Iterator[TestClient]:
    """HTTP-РєР»РёРµРЅС‚ РїРѕРІРµСЂС… РїСЂРёР»РѕР¶РµРЅРёСЏ (lifespan РІС‹РїРѕР»РЅСЏРµС‚СЃСЏ)."""
    from app.api.app import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _clean_tables(client: TestClient) -> Iterator[None]:
    """РћС‡РёСЃС‚РёС‚СЊ С‚Р°Р±Р»РёС†С‹ РїРµСЂРµРґ РєР°Р¶РґС‹Рј С‚РµСЃС‚РѕРј."""

    async def _truncate() -> None:
        conn = await _connect(TEST_DB)
        try:
            await conn.execute("TRUNCATE todo_items, todo_lists RESTART IDENTITY CASCADE")
        finally:
            await conn.close()

    asyncio.run(_truncate())
    yield
