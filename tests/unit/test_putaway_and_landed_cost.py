"""Unit tests for PutawayRuleEngine and LandedCostService."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.models import Product, Supplier, Warehouse, WarehouseBin, WarehouseZone
from stockmaster.schemas.purchase import PurchaseItemCreate, PurchaseOrderCreate
from stockmaster.services.landed_cost_service import LandedCostService
from stockmaster.services.purchase_service import PurchaseService
from stockmaster.services.putaway_rules_service import PutawayRuleEngine


def test_putaway_rule_engine_and_landed_cost(db_session: Session) -> None:
    """Verify perishable/picking putaway bin selection and landed cost allocation."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    z_cold = WarehouseZone(warehouse_id=wh.id, code="Z-COLD", name="Cold", zone_type="cold")
    z_pick = WarehouseZone(warehouse_id=wh.id, code="Z-PCK", name="Picking", zone_type="picking")
    db_session.add_all([z_cold, z_pick])
    db_session.flush()
    db_session.add_all(
        [
            WarehouseBin(zone_id=z_cold.id, code="C-01", capacity_units=100),
            WarehouseBin(zone_id=z_pick.id, code="P-01", capacity_units=100),
        ]
    )

    sup = Supplier(code="SUP-LC", name="Landed Cost Supplier")
    p_perish = Product(
        sku="SKU-PER-01",
        name="Cold Product",
        purchase_price=Decimal("20.00"),
        selling_price=Decimal("40.00"),
        is_perishable=True,
    )
    p_std = Product(
        sku="SKU-STD-01",
        name="Standard Product",
        purchase_price=Decimal("50.00"),
        selling_price=Decimal("90.00"),
        is_perishable=False,
    )
    db_session.add_all([sup, p_perish, p_std])
    db_session.commit()

    putaway = PutawayRuleEngine(db_session)
    rec1 = putaway.recommend_bin(warehouse_id=wh.id, product_id=p_perish.id, quantity=20)
    assert rec1["matched"] is True and rec1["recommended_zone_code"] == "Z-COLD"

    rec2 = putaway.recommend_bin(warehouse_id=wh.id, product_id=p_std.id, quantity=20)
    assert rec2["matched"] is True and rec2["recommended_zone_code"] == "Z-PCK"

    po = PurchaseService(db_session).create_purchase_order(
        PurchaseOrderCreate(
            supplier_id=sup.id,
            warehouse_id=wh.id,
            items=[
                PurchaseItemCreate(product_id=p_perish.id, quantity_ordered=10, unit_cost=Decimal("20.00")),
                PurchaseItemCreate(product_id=p_std.id, quantity_ordered=10, unit_cost=Decimal("80.00")),
            ],
        )
    )
    lc = LandedCostService(db_session).allocate_to_purchase_order(
        po.id,
        freight_cost=Decimal("100.00"),
        customs_duty=Decimal("50.00"),
        insurance_cost=Decimal("50.00"),
        method="by_value",
        create_cost_layers=True,
    )
    assert lc["total_landed_charges"] == 200.0
    assert lc["allocations"][0]["allocated_landed_total"] == 40.0
    assert lc["allocations"][1]["allocated_landed_total"] == 160.0
