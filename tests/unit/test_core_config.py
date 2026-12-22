"""Unit tests for core configuration, constants, exceptions, and logging."""

from __future__ import annotations

import logging
from pathlib import Path

from stockmaster.core.config import Settings, get_settings
from stockmaster.core.constants import (
    PurchaseOrderStatus,
    RoleName,
    SalesOrderStatus,
    StockMovementType,
    ValuationMethod,
)
from stockmaster.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    InsufficientStockError,
    NotFoundError,
    StockMasterError,
    ValidationError,
)
from stockmaster.core.logging_config import configure_logging


def test_settings_defaults_and_sqlite_detection(tmp_path: Path) -> None:
    """Verify default settings resolve paths and detect SQLite."""
    settings = Settings(
        upload_dir=tmp_path / "uploads",
        export_dir=tmp_path / "exports",
        backup_dir=tmp_path / "backups",
        log_dir=tmp_path / "logs",
    )
    settings.ensure_directories()

    assert settings.app_name == "StockMaster"
    assert settings.is_sqlite is True
    assert settings.upload_dir.exists()
    assert settings.export_dir.exists()
    assert settings.backup_dir.exists()
    assert settings.log_dir.exists()


def test_get_settings_cached() -> None:
    """Verify get_settings returns a cached Settings instance."""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


def test_domain_enums_values() -> None:
    """Verify core domain enumerations contain expected enterprise values."""
    assert RoleName.SUPER_ADMIN == "super_admin"
    assert RoleName.WAREHOUSE_MANAGER == "warehouse_manager"
    assert StockMovementType.PURCHASE_RECEIPT == "purchase_receipt"
    assert PurchaseOrderStatus.PARTIALLY_RECEIVED == "partially_received"
    assert SalesOrderStatus.CONFIRMED == "confirmed"
    assert ValuationMethod.FIFO == "fifo"
    assert ValuationMethod.WEIGHTED_AVERAGE == "weighted_average"


def test_exception_hierarchy_and_status_codes() -> None:
    """Verify custom exceptions carry HTTP status codes and structured details."""
    err = InsufficientStockError("Not enough stock", details={"sku": "SKU-001", "available": 2})
    assert isinstance(err, StockMasterError)
    assert err.status_code == 400
    assert err.error_code == "INSUFFICIENT_STOCK"
    assert err.details["sku"] == "SKU-001"

    assert NotFoundError("missing").status_code == 404
    assert ConflictError("dup").status_code == 409
    assert ValidationError("bad").status_code == 422
    assert AuthenticationError("unauth").status_code == 401
    assert AuthorizationError("forbidden").status_code == 403
    assert BusinessRuleError("rule").status_code == 400


def test_configure_logging_returns_logger() -> None:
    """Verify logging configuration initializes handlers cleanly."""
    logger = configure_logging("INFO")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "stockmaster"
    assert len(logger.handlers) >= 1
