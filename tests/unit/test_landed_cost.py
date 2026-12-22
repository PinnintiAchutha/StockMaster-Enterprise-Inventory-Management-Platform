"""Unit and API tests for Offline FX Rates and Landed Cost Allocation."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.models import Product, Supplier, Warehouse
from stockmaster.schemas.landed_cost import CurrencyRateCreate, LandedCostVoucherCreate
from stockmaster.schemas.purchase import PurchaseItemCreate, PurchaseOrderCreate
from stockmaster.services.landed_cost_p4_service import (
    LandedCostVoucherService,
    OfflineCurrencyService,
)
from stockmaster.services.purchase_service import PurchaseService


def test_offline_currency_triangulation(db_session: Session) -> None:
    """Verify direct, inverse, and USD-triangulated offline FX conversions."""
    fx = OfflineCurrencyService(db_session)
    today = date.today()
    fx.upsert_rate(
        CurrencyRateCreate(base_currency="EUR", quote_currency="USD", exchange_rate=Decimal("1.10"), effective_date=today)
    )
    fx.upsert_rate(
        CurrencyRateCreate(base_currency="USD", quote_currency="JPY", exchange_rate=Decimal("150.00"), effective_date=today)
    )

    res_direct = fx.convert(Decimal("100.00"), "EUR", "USD")
    assert res_direct.converted_amount == Decimal("110.00")

    res_inv = fx.convert(Decimal("110.00"), "USD", "EUR")
    assert res_inv.converted_amount == Decimal("100.00")

    res_tri = fx.convert(Decimal("10.00"), "EUR", "JPY")
    assert res_tri.converted_amount == Decimal("1650.00")


def test_landed_cost_allocation_by_value(db_session: Session) -> None:
    """Verify landed cost overhead allocation across multi-item POs."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    sup = Supplier(code="SUP-LC-1", name="Global Freight Supplier")
    p1 = Product(sku="SKU-LC-1", name="Item A", purchase_price=Decimal("10.00"), selling_price=Decimal("25.00"))
    p2 = Product(sku="SKU-LC-2", name="Item B", purchase_price=Decimal("30.00"), selling_price=Decimal("60.00"))
    db_session.add_all([sup, p1, p2])
    db_session.flush()

    po = PurchaseService(db_session).create_purchase_order(
        PurchaseOrderCreate(
            supplier_id=sup.id,
            warehouse_id=wh.id,
            items=[
                PurchaseItemCreate(product_id=p1.id, quantity_ordered=10, unit_cost=Decimal("10.00")),
                PurchaseItemCreate(product_id=p2.id, quantity_ordered=10, unit_cost=Decimal("30.00")),
            ],
        )
    )

    lc = LandedCostVoucherService(db_session)
    voucher = lc.create_voucher(
        LandedCostVoucherCreate(
            purchase_order_id=po.id,
            freight_cost=Decimal("300.00"),
            customs_duty=Decimal("100.00"),
            allocation_method="by_value",
        )
    )
    allocated = lc.allocate_voucher(voucher.id)
    assert allocated.status == "allocated"
    assert len(allocated.lines) == 2
    by_prod = {line.product_id: line for line in allocated.lines}
    assert by_prod[p1.id].allocated_overhead_total == Decimal("100.00")
    assert by_prod[p2.id].allocated_overhead_total == Decimal("300.00")
    assert by_prod[p1.id].effective_landed_unit_cost == Decimal("20.0000")
    assert by_prod[p2.id].effective_landed_unit_cost == Decimal("60.0000")


def test_landed_cost_api(api_client: TestClient) -> None:
    """Verify /api/v1/landed-cost endpoints end-to-end."""
    tok = api_client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    fx_resp = api_client.post(
        "/api/v1/landed-cost/fx-rates",
        json={"base_currency": "GBP", "quote_currency": "USD", "exchange_rate": "1.25", "effective_date": str(date.today())},
        headers=headers,
    )
    assert fx_resp.status_code == 201
    conv = api_client.get("/api/v1/landed-cost/fx-convert?amount=200&from_currency=GBP&to_currency=USD", headers=headers)
    assert conv.status_code == 200
    assert Decimal(conv.json()["converted_amount"]) == Decimal("250.00")
