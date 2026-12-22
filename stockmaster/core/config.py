"""Application configuration management using Pydantic Settings.

All configuration is loaded from environment variables or a local .env file.
No external API keys are required or used.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Centralized application settings for StockMaster."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application metadata
    app_name: str = Field(default="StockMaster")
    app_env: Literal["development", "testing", "staging", "production"] = Field(default="development")
    app_version: str = Field(default="1.0.0")
    debug: bool = Field(default=False)

    # Database settings (SQLite default, PostgreSQL optional)
    database_url: str = Field(default=f"sqlite:///{(BASE_DIR / 'data' / 'stockmaster.db').as_posix()}")
    db_echo: bool = Field(default=False)
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)

    # Security & JWT (100% local)
    secret_key: str = Field(default="stockmaster-local-dev-secret-key-change-in-production-2026")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    max_failed_login_attempts: int = Field(default=5, ge=1, le=20)
    lockout_duration_minutes: int = Field(default=15, ge=1, le=1440)
    password_min_length: int = Field(default=8, ge=6, le=128)

    # Server settings
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000, ge=1, le=65535)
    streamlit_port: int = Field(default=8501, ge=1, le=65535)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8501", "http://127.0.0.1:8501"])

    # Local storage directories
    upload_dir: Path = Field(default=BASE_DIR / "data" / "uploads")
    export_dir: Path = Field(default=BASE_DIR / "data" / "exports")
    backup_dir: Path = Field(default=BASE_DIR / "data" / "backups")
    log_dir: Path = Field(default=BASE_DIR / "logs")
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)

    # Business defaults
    default_currency: str = Field(default="USD", min_length=3, max_length=3)
    default_tax_rate: float = Field(default=0.0, ge=0.0, le=100.0)
    low_stock_default_threshold: int = Field(default=10, ge=0)
    expiry_warning_days: int = Field(default=30, ge=1, le=365)
    dead_stock_days: int = Field(default=90, ge=1, le=730)
    default_page_size: int = Field(default=25, ge=1, le=500)
    max_page_size: int = Field(default=200, ge=10, le=1000)

    @field_validator("upload_dir", "export_dir", "backup_dir", "log_dir", mode="before")
    @classmethod
    def _resolve_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = BASE_DIR / path
        return path

    @property
    def is_sqlite(self) -> bool:
        """Return True if configured database uses SQLite."""
        return self.database_url.startswith("sqlite")

    def ensure_directories(self) -> None:
        """Create required local storage directories if missing."""
        for directory in (self.upload_dir, self.export_dir, self.backup_dir, self.log_dir):
            directory.mkdir(parents=True, exist_ok=True)
        if self.is_sqlite:
            (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
