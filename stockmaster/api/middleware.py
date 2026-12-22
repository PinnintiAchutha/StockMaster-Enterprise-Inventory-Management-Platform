"""FastAPI middleware and global exception handlers."""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from stockmaster.core.exceptions import StockMasterError

logger = logging.getLogger("stockmaster.api")


def register_exception_handlers(app: FastAPI) -> None:
    """Register structured JSON error handlers for domain and unexpected exceptions."""

    @app.exception_handler(StockMasterError)
    async def handle_stockmaster_error(_request: Request, exc: StockMasterError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )


def register_middlewares(app: FastAPI) -> None:
    """Attach security headers and request timing middleware."""

    @app.middleware("http")
    async def security_and_timing_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response
