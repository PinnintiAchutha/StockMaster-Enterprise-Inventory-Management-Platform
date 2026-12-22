"""Unit tests for AnalyticsService, ReportingService, and BackupService."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Product
from stockmaster.services.analytics_service import AnalyticsService
from stockmaster.services.backup_service import BackupService
from stockmaster.services.reporting_service import ReportingService


def test_analytics_kpis_forecast_and_valuation(db_session: Session) -> None:
    """Verify real-time KPIs, reorder suggestions, NumPy forecasting, and valuation."""
    seed_sample_data(db_session)
    analytics = AnalyticsService(db_session)

    kpis = analytics.get_dashboard_kpis()
    assert kpis.total_products == 10
    assert kpis.total_warehouses == 2
    assert kpis.total_inventory_value > 0
    assert kpis.low_stock_products >= 1

    suggestions = analytics.get_reorder_suggestions()
    assert len(suggestions) >= 1

    prod = db_session.query(Product).first()
    assert prod is not None
    forecast = analytics.forecast_product_demand(prod.id, lookback_days=30, horizon_days=7)
    assert len(forecast.forecast) == 7

    profitability = analytics.get_product_profitability()
    assert len(profitability) == 10

    sup_perf = analytics.get_supplier_performance()
    assert len(sup_perf) == 3

    valuation = analytics.get_valuation_comparison()
    assert len(valuation) == 10

    trends = analytics.get_monthly_trends()
    assert len(trends) >= 1

    cat_dist = analytics.get_category_distribution()
    assert len(cat_dist) >= 1


def test_reporting_exports_all_formats(db_session: Session, tmp_path: Path) -> None:
    """Verify PDF, XLSX, CSV, and JSON report generation and history tracking."""
    settings = get_settings()
    settings.export_dir = tmp_path / "exports"
    settings.ensure_directories()

    seed_sample_data(db_session)
    rep = ReportingService(db_session)

    for fmt in ("json", "csv", "xlsx", "pdf"):
        data, media_type, filename = rep.export_report("daily_inventory", fmt)
        assert len(data) > 0
        assert filename.endswith(f".{fmt}")
        if fmt == "pdf":
            assert data.startswith(b"%PDF")


def test_backup_and_list_cycle(tmp_path: Path) -> None:
    """Verify local SQLite ZIP backup creation and listing."""
    settings = get_settings()
    db_file = tmp_path / "backup_src.db"
    db_file.write_bytes(b"SQLite format 3\x00dummy")
    settings.database_url = f"sqlite:///{db_file.as_posix()}"
    settings.backup_dir = tmp_path / "backups"
    settings.ensure_directories()

    svc = BackupService()
    created = svc.create_backup(label="unit")
    assert created["size_bytes"] > 0

    backups = svc.list_backups()
    assert len(backups) == 1
    assert backups[0]["filename"] == created["filename"]
