"""FastAPI application factory for StockMaster."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from stockmaster.api.middleware import register_exception_handlers, register_middlewares
from stockmaster.api.v1.router import api_router
from stockmaster.core.config import get_settings
from stockmaster.core.logging_config import configure_logging
from stockmaster.db.init_db import init_database


@asynccontextmanager
async def lifespan(_app: FastAPI):  # type: ignore[no-untyped-def]
    """Initialize logging, local directories, and database schema on startup."""
    configure_logging()
    init_database()
    yield


def create_app() -> FastAPI:
    """Construct and configure the StockMaster FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} Enterprise Inventory Platform",
        version=settings.app_version,
        description="Offline-first Enterprise Inventory Management API (Zero external API keys).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_middlewares(app)
    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
