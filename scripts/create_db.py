"""Создание базы данных (выполняется в ``postgres``).

Запуск::

    python scripts/create_db.py
    python scripts/create_db.py --drop   # пересоздать с нуля

Хост, порт, пользователь, пароль и имя базы берутся из ENV (``.env``).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncpg  # noqa: E402

from app.config import get_settings  # noqa: E402


async def create_database(drop: bool = False) -> None:
    settings = get_settings()
    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        database="postgres",
    )
    try:
        exists = await conn.fetchval(
            "select 1 from pg_database where datname = $1", settings.postgres_db
        )
        if exists and drop:
            await conn.execute(
                f'DROP DATABASE IF EXISTS "{settings.postgres_db}" WITH (FORCE)'
            )
            print(f"База {settings.postgres_db} удалена")
            exists = False
        if not exists:
            await conn.execute(f'CREATE DATABASE "{settings.postgres_db}"')
            print(f"База {settings.postgres_db} создана")
        else:
            print(f"База {settings.postgres_db} уже существует")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Создать базу данных приложения")
    parser.add_argument("--drop", action="store_true", help="удалить базу перед созданием")
    args = parser.parse_args()
    asyncio.run(create_database(drop=args.drop))


if __name__ == "__main__":
    main()
