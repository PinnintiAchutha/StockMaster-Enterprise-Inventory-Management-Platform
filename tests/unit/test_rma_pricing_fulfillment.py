"""Unit tests for PickPackShipService, RMAService, and PricingTaxEngine."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import Customer, DiscountRule, Product, Warehouse
from stockmaster.schemas.rma_fulfillment import (
    FulfillmentWaveCreate,
    PriceQuoteRequest,
    RMACreate,
    RMAInspectRequest,
    TieredDiscountCreate,
)
from stockmaster.schemas.sales import SalesItemCreate, SalesOrderCreate
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.pick_pack_ship_service import PickPackShipService
from stockmaster.services.pricing_tax_engine import PricingTaxEngine
from stockmaster.services.rma_service import RMAService
from stockmaster.services.sales_service import SalesService


def test_pick_pack_ship_rma_and_pricing_engine(db_session: Session) -> None:
    """Verify Pick-Pack-Ship stages, RMA grading/restock, and tiered pricing/tax quotes."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    cust = Customer(code="CUST-RMA", name="RMA Customer")
    prod = Product(
        sku="SKU-RMA-01",
        name="Fulfillment Test Item",
        purchase_price=Decimal("40.00"),
        selling_price=Decimal("100.00"),
        tax_percent=Decimal("10.000"),
    )
    db_session.add_all([cust, prod])
    db_session.flush()
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=50, movement_type=StockMovementType.INITIAL_STOCK
    )
    db_session.commit()

    so = SalesService(db_session).create_sales_order(
        SalesOrderCreate(
            customer_id=cust.id,
            warehouse_id=wh.id,
            items=[SalesItemCreate(product_id=prod.id, quantity_ordered=10)],
        )
    )

    pps = PickPackShipService(db_session)
    wave = pps.start_wave(FulfillmentWaveCreate(sales_order_id=so.id))
    assert wave.status == "picking"
    wave = pps.mark_picked(wave.id)
    assert wave.status == "packing"
    wave = pps.mark_packed(wave.id)
    assert wave.status == "packed"
    wave = pps.mark_shipped(wave.id, carrier="DHL", tracking_number="DHL-12345")
    assert wave.status == "shipped"

    rma_svc = RMAService(db_session)
    rma = rma_svc.create_rma(RMACreate(sales_order_id=so.id, product_id=prod.id, quantity=2, reason="Wrong color"))
    rma = rma_svc.approve_rma(rma.id)
    rma = rma_svc.inspect_and_refund(
        rma.id, RMAInspectRequest(inspection_grade="A_new", refund_amount=Decimal("200.00"))
    )
    assert rma.status == "refunded"
    assert rma.credit_memo_number is not None
    assert InventoryService(db_session).inv_repo.get_total_on_hand(prod.id) == 52

    pricing = PricingTaxEngine(db_session)
    pricing.create_tiered_discount(
        TieredDiscountCreate(name="10+ Units 15% Off", product_id=prod.id, min_quantity=10, discount_percent=Decimal("15.00"))
    )
    db_session.add(DiscountRule(code="PROMO50", name="$50 Off", discount_type="fixed", value=Decimal("50.00")))
    db_session.commit()

    quote = pricing.quote_price(PriceQuoteRequest(product_id=prod.id, quantity=10, promo_code="PROMO50"))
    assert quote["tiered_discount_amount"] == 150.0
    assert quote["promo_discount_amount"] == 50.0
    assert quote["taxable_subtotal"] == 800.0
    assert quote["tax_amount"] == 80.0
    assert quote["final_total"] == 880.0
