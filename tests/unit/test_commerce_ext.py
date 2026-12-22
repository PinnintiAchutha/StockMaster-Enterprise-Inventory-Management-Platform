"""Unit and API tests for Variants, Barcode Scanner, Vendor Contracts, Customer Ledger, and Price Lists."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Customer, Product, Supplier, Warehouse
from stockmaster.schemas.commerce_ext import (
    PriceListCreate,
    PriceListItemCreate,
    ProductVariantCreate,
    ScanEventCreate,
    ScanSessionCreate,
    VendorContractCreate,
)
from stockmaster.services.barcode_scanner_service import BarcodeScannerService
from stockmaster.services.commerce_ext_service import (
    CustomerLedgerService,
    PriceListService,
    VendorContractService,
)
from stockmaster.services.variant_service import VariantService


def test_variants_scanner_contracts_ledger_and_pricelists(db_session: Session) -> None:
    """Verify VariantService, BarcodeScannerService, VendorContract, CustomerLedger, and PriceList."""
    seed_sample_data(db_session)
    prod = db_session.query(Product).first()
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    sup = db_session.query(Supplier).first()
    cust = db_session.query(Customer).first()
    assert prod is not None and sup is not None and cust is not None

    var_svc = VariantService(db_session)
    var = var_svc.create_variant(
        ProductVariantCreate(
            product_id=prod.id,
            variant_sku="SKU-VAR-001",
            barcode="998877665544",
            attributes={"color": "Black", "size": "Large"},
            additional_cost=Decimal("5.00"),
            additional_price=Decimal("10.00"),
            stock_quantity=15,
        )
    )
    var_svc.adjust_variant_stock(var.id, 5)
    pricing = var_svc.get_effective_pricing(var.id)
    assert pricing["stock_quantity"] == 20

    scn_svc = BarcodeScannerService(db_session)
    sess = scn_svc.start_session(ScanSessionCreate(workflow_type="receiving", warehouse_id=wh.id))
    scn_svc.record_scan(sess.id, ScanEventCreate(barcode_value=prod.sku, quantity=3))
    scn_svc.record_scan(sess.id, ScanEventCreate(barcode_value="UNKNOWN-BARCODE", quantity=1))
    summary = scn_svc.close_session(sess.id)
    assert summary["total_scans"] == 4
    assert summary["unmatched_scans"] == 1

    ctr_svc = VendorContractService(db_session)
    ctr = ctr_svc.create_contract(
        VendorContractCreate(
            supplier_id=sup.id,
            title="Annual Hardware Master Agreement",
            start_date=date.today() - timedelta(days=30),
            end_date=date.today() + timedelta(days=335),
            min_annual_commitment=Decimal("10000.00"),
            discount_rebate_pct=Decimal("3.50"),
        )
    )
    att = ctr_svc.evaluate_commitment(ctr.id)
    assert att["contract_number"] == ctr.contract_number

    ledger_svc = CustomerLedgerService(db_session)
    ledger = ledger_svc.get_customer_ledger(cust.id)
    assert ledger["customer_id"] == cust.id
    pts = ledger_svc.award_loyalty_points(cust.id, Decimal("250.00"))
    assert pts == 25

    pl_svc = PriceListService(db_session)
    pl = pl_svc.create_price_list(PriceListCreate(code="VIP-B2B", name="VIP Wholesale"))
    pl_svc.set_item_price(pl.id, PriceListItemCreate(product_id=prod.id, unit_price=Decimal("77.00"), min_qty=5))
    assert pl_svc.resolve_price(pl.id, prod.id, quantity=5) == Decimal("77.00")
    assert pl_svc.resolve_price(pl.id, prod.id, quantity=1) == prod.selling_price


def test_commerce_ext_api_endpoints(api_client: TestClient) -> None:
    """Verify /variants, /scanner, /contracts, /customers/{id}/ledger, and /price-lists API."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    sup_id = api_client.post("/api/v1/suppliers", json={"code": "S-EXT", "name": "Ext Sup"}, headers=headers).json()["id"]
    cust_id = api_client.post("/api/v1/customers", json={"code": "C-EXT", "name": "Ext Cust"}, headers=headers).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-EXT-01", "name": "Ext Product", "purchase_price": "20.00", "selling_price": "40.00"},
        headers=headers,
    ).json()["id"]

    v = api_client.post(
        "/api/v1/variants",
        json={"product_id": prod_id, "variant_sku": "SKU-EXT-01-RED", "attributes": {"color": "Red"}},
        headers=headers,
    )
    assert v.status_code == 201
    v_id = v.json()["id"]
    assert len(api_client.get(f"/api/v1/products/{prod_id}/variants", headers=headers).json()) == 1
    assert api_client.get(f"/api/v1/variants/{v_id}/pricing", headers=headers).status_code == 200

    s = api_client.post("/api/v1/scanner/sessions", json={"workflow_type": "picking", "warehouse_id": wh_id}, headers=headers).json()
    assert api_client.post(f"/api/v1/scanner/sessions/{s['id']}/scan", json={"barcode_value": "SKU-EXT-01", "quantity": 2}, headers=headers).status_code == 201
    assert api_client.post(f"/api/v1/scanner/sessions/{s['id']}/close", headers=headers).json()["total_scans"] == 2

    ctr = api_client.post(
        "/api/v1/contracts",
        json={
            "supplier_id": sup_id,
            "title": "2026 Supply SLA",
            "start_date": date.today().isoformat(),
            "end_date": (date.today() + timedelta(days=180)).isoformat(),
        },
        headers=headers,
    )
    assert ctr.status_code == 201
    assert len(api_client.get("/api/v1/contracts", headers=headers).json()) == 1
    assert api_client.get(f"/api/v1/contracts/{ctr.json()['id']}/attainment", headers=headers).status_code == 200

    assert api_client.get(f"/api/v1/customers/{cust_id}/ledger", headers=headers).status_code == 200
    assert api_client.post(f"/api/v1/customers/{cust_id}/loyalty?purchase_amount=100", headers=headers).json()["loyalty_points"] == 10

    pl = api_client.post("/api/v1/price-lists", json={"code": "PL-1", "name": "Tier 1"}, headers=headers).json()
    assert api_client.post(
        f"/api/v1/price-lists/{pl['id']}/items",
        json={"product_id": prod_id, "unit_price": "32.00", "min_qty": 2},
        headers=headers,
    ).status_code == 201
    assert api_client.get(f"/api/v1/price-lists/{pl['id']}/resolve?product_id={prod_id}&quantity=2", headers=headers).json()["unit_price"] == 32.0
