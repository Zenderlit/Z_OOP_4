"""Применить схему БД из ``scripts/schema.sql``.

Запуск::

    python scripts/apply_schema.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncpg  # noqa: E402

from app.config import get_settings  # noqa: E402

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


async def apply_schema() -> None:
    settings = get_settings()
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        database=settings.postgres_db,
    )
    try:
        await conn.execute(sql)
        rows = await conn.fetch(
            "select table_name from information_schema.tables "
            "where table_schema = 'public' order by table_name"
        )
        print("Таблицы:", ", ".join(row["table_name"] for row in rows))
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(apply_schema())
