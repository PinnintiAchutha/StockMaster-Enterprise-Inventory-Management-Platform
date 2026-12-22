"""Targeted unit tests for backup restore, EOQ sensitivity, multi-echelon rebalancing, and Excel import."""

from __future__ import annotations

import io
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.db.session import reset_engine
from stockmaster.models import Product, Warehouse
from stockmaster.services.backup_service import BackupService
from stockmaster.services.intelligence.eoq_rop import EOQOptimizer
from stockmaster.services.intelligence.multi_echelon import MultiEchelonBalancer
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.product_service import ProductService
from stockmaster.services.warehouse_service import WarehouseService


def test_backup_restore_and_eoq_sensitivity(tmp_path: Path, db_session: Session) -> None:
    """Verify backup restore roundtrip and EOQ cost sensitivity curve."""
    settings = get_settings()
    orig_url = settings.database_url
    orig_backup_dir = settings.backup_dir
    db_file = tmp_path / "restore_test.db"
    db_file.write_bytes(b"original-db-bytes")
    settings.database_url = f"sqlite:///{db_file.as_posix()}"
    settings.backup_dir = tmp_path / "backups"
    settings.ensure_directories()

    try:
        svc = BackupService()
        created = svc.create_backup(label="test")
        db_file.write_bytes(b"corrupted-db-bytes")

        res = svc.restore_backup(created["filename"])
        assert res["status"] == "restored"
        assert db_file.read_bytes() == b"original-db-bytes"
    finally:
        settings.database_url = orig_url
        settings.backup_dir = orig_backup_dir
        reset_engine()

    curve = EOQOptimizer(db_session).generate_eoq_sensitivity(
        annual_demand=1200.0,
        ordering_cost=50.0,
        holding_cost_per_unit=10.0,
        optimal_eoq=110,
    )
    assert len(curve) == 7
    assert curve[3]["order_quantity"] == 110.0


def test_multi_echelon_rebalancing_and_excel_import_and_wh_delete(db_session: Session) -> None:
    """Verify multi-echelon surplus-to-deficit transfer recommendations, Excel import, and warehouse delete guard."""
    wh1 = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    wh2 = Warehouse(code="WH-DEF", name="Deficit Hub", total_capacity_units=10000)
    prod = Product(
        sku="SKU-REB-01",
        name="Rebalance Item",
        purchase_price=Decimal("20.00"),
        selling_price=Decimal("40.00"),
        min_stock=15,
        reorder_level=20,
        max_stock=200,
    )
    db_session.add_all([wh2, prod])
    db_session.flush()

    inv_svc = InventoryService(db_session)
    inv_svc.apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh1.id,
        quantity_delta=100,
        movement_type=StockMovementType.INITIAL_STOCK,
    )
    inv_svc.apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh2.id,
        quantity_delta=5,
        movement_type=StockMovementType.INITIAL_STOCK,
    )
    db_session.commit()

    recs = MultiEchelonBalancer(db_session).recommend_rebalancing()
    assert len(recs) >= 1
    assert recs[0]["recommended_quantity"] == 15

    with pytest.raises(BusinessRuleError):
        WarehouseService(db_session).delete_warehouse(wh1.id)

    df = pd.DataFrame(
        [{"sku": "SKU-XLSX-01", "name": "Excel Product", "purchase_price": 12.0, "selling_price": 24.0}]
    )
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    summary = ProductService(db_session).import_from_bytes(buf.getvalue(), ".xlsx")
    assert summary.created_count == 1
