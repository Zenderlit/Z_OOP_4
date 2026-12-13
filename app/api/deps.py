"""Зависимости FastAPI и обработчики доменных ошибок."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.errors import DomainError

logger = logging.getLogger(__name__)


def install_error_handlers(app: FastAPI) -> None:
    """Перевести доменные ошибки в корректные HTTP-коды.

    Домен ничего не знает про HTTP — перевод делается здесь, в слое API.
    """

    @app.exception_handler(DomainError)
    async def _handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": exc.message,
                "error": type(exc).__name__,
                "path": request.url.path,
            },
        )
