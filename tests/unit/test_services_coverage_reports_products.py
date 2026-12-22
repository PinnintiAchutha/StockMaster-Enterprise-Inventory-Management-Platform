"""Unit tests covering ProductService I/O and all 15 ReportingService report types."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Warehouse
from stockmaster.schemas.product import ProductCreate, ProductUpdate
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.product_service import ProductService
from stockmaster.services.reporting_service import SUPPORTED_REPORTS, ReportingService


def test_product_service_crud_import_export_and_guards(db_session: Session, tmp_path: Path) -> None:
    """Verify product creation, update, delete guard, image upload, CSV import, and export."""
    settings = get_settings()
    settings.upload_dir = tmp_path / "uploads"
    settings.ensure_directories()

    svc = ProductService(db_session)
    sku = svc.generate_unique_sku("TST")
    prod = svc.create_product(
        ProductCreate(
            sku=sku,
            name="Test Managed Product",
            purchase_price=Decimal("20.00"),
            selling_price=Decimal("35.00"),
            min_stock=5,
            max_stock=100,
        )
    )
    updated = svc.update_product(prod.id, ProductUpdate(name="Updated Product", min_stock=8))
    assert updated.name == "Updated Product"

    img_prod = svc.save_product_image(prod.id, "thumb.png", b"\x89PNG\r\n\x1a\n123")
    assert img_prod.image_path is not None

    wh = db_session.query(Warehouse).first()
    assert wh is not None
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh.id,
        quantity_delta=5,
        movement_type=StockMovementType.INITIAL_STOCK,
    )
    with pytest.raises(BusinessRuleError):
        svc.delete_product(prod.id)

    InventoryService(db_session).apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh.id,
        quantity_delta=-5,
        movement_type=StockMovementType.ADJUSTMENT_REMOVE,
    )
    svc.delete_product(prod.id)

    csv_data = (
        b"sku,name,purchase_price,selling_price,min_stock,max_stock,reorder_level\n"
        b"SKU-CSV-01,CSV Item One,10.0,18.0,5,100,15\n"
        b",Invalid Row,10.0,18.0,5,100,15\n"
    )
    summary = svc.import_from_bytes(csv_data, ".csv")
    assert summary.created_count == 1
    assert summary.failed_count == 1

    df = svc.export_products_dataframe()
    assert len(df) >= 1


def test_all_15_enterprise_report_types(db_session: Session, tmp_path: Path) -> None:
    """Verify every supported enterprise report builds rows cleanly."""
    settings = get_settings()
    settings.export_dir = tmp_path / "exports"
    settings.ensure_directories()

    seed_sample_data(db_session)
    rep = ReportingService(db_session)

    for report_type in sorted(SUPPORTED_REPORTS):
        rows = rep.build_report_rows(report_type)
        assert isinstance(rows, list)

    with pytest.raises(BusinessRuleError):
        rep.build_report_rows("nonexistent_report")
