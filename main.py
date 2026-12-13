"""Точка входа: запуск приложения через uvicorn.

Запуск::

    python main.py
    # или
    python -m uvicorn app.api.app:create_app --factory --host 0.0.0.0 --port 8000

Пример из методички (https://www.uvicorn.org/#uvicornrun)::

    if __name__ == '__main__':
        app = FastAPI()
        bootstrap(app)
        uvicorn.run(app, host="0.0.0.0", port=8000)
"""

from __future__ import annotations

import logging

import uvicorn

from app.api.app import create_app
from app.config import get_settings


def bootstrap() -> "FastAPI":
    """Собрать приложение (аналог ``bootstrap`` из примера методички)."""
    return create_app()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    uvicorn.run(
        bootstrap(),
        host=settings.app_host,
        port=settings.app_port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
