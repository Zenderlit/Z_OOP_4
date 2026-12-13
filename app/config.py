"""Настройки приложения.

Все параметры подключения к PostgreSQL берутся из переменных окружения
(при локальном запуске дополнительно подхватывается файл ``.env``).
Пример переменных — см. ``.env.example``.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Настройки приложения, читаемые из ENV (регистр не важен)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- HTTP ---
    app_name: str = "Todo OOP Lab 4"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # --- PostgreSQL ---
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    postgres_db: str = "oop_todo_lab4"
    postgres_pool_size: int = 10
    postgres_pool_timeout: int = 30
    postgres_echo: bool = False

    # Создавать таблицы при старте (удобно для лабораторных).
    auto_create_schema: bool = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_dsn(self) -> str:
        """DSN для SQLAlchemy + asyncpg."""
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)

    @property
    def safe_dsn(self) -> str:
        """DSN без пароля — для логов."""
        return URL.create(
            drivername="postgresql",
            username=self.postgres_user,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Кэшированный экземпляр настроек (читается один раз за процесс)."""
    return Settings()
