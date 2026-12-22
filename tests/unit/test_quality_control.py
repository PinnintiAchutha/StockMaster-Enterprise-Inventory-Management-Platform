"""Unit and API tests for Quality Control, Supplier Compliance, and Rebate Settlement."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.models import Product, Supplier, Warehouse
from stockmaster.schemas.quality_control import (
    ComplianceDocCreate,
    ComplianceDocVerify,
    InspectionLotCreate,
    InspectionResultSubmit,
    QualityDefectCreate,
    RebateAgreementCreate,
)
from stockmaster.services.quality_control_service import (
    QualityControlService,
    RebateSettlementService,
    SupplierComplianceService,
)


def test_quality_control_lot_and_supplier_scorecard(db_session: Session) -> None:
    """Verify QC lot evaluation, defect tracking, and supplier scorecard calculation."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    sup = Supplier(code="SUP-QC-1", name="QC Precision Co")
    prod = Product(sku="SKU-QC-1", name="Precision Valve", purchase_price=Decimal("15.00"), selling_price=Decimal("35.00"))
    db_session.add_all([sup, prod])
    db_session.flush()

    svc = QualityControlService(db_session)
    lot1 = svc.create_lot(
        InspectionLotCreate(product_id=prod.id, warehouse_id=wh.id, supplier_id=sup.id, sample_size=100)
    )
    evaluated1 = svc.submit_inspection(
        lot1.id,
        InspectionResultSubmit(
            inspected_qty=100,
            passed_qty=99,
            failed_qty=1,
            defects=[QualityDefectCreate(defect_code="SCRATCH", severity="minor", quantity=1)],
        ),
    )
    assert evaluated1.disposition == "released"
    assert evaluated1.defect_rate_pct == Decimal("1.00")

    lot2 = svc.create_lot(
        InspectionLotCreate(product_id=prod.id, warehouse_id=wh.id, supplier_id=sup.id, sample_size=50)
    )
    evaluated2 = svc.submit_inspection(
        lot2.id,
        InspectionResultSubmit(
            inspected_qty=50,
            passed_qty=40,
            failed_qty=10,
            defects=[QualityDefectCreate(defect_code="CRACK", severity="critical", quantity=2)],
        ),
    )
    assert evaluated2.disposition == "rejected"

    scorecard = svc.supplier_quality_scorecard(sup.id)
    assert scorecard.total_lots == 2
    assert scorecard.released_lots == 1
    assert scorecard.rejected_lots == 1
    assert scorecard.critical_defects == 2
    assert scorecard.quality_grade == "D"


def test_supplier_compliance_onboarding_and_rebates(db_session: Session) -> None:
    """Verify compliance document verification, expiry alerts, and rebate accrual/settlement."""
    sup = Supplier(code="SUP-COMP-1", name="Compliant Logistics")
    db_session.add(sup)
    db_session.flush()

    comp = SupplierComplianceService(db_session)
    today = date.today()
    for doc_type, num in [("tax_cert", "TAX-100"), ("insurance", "INS-200"), ("nda", "NDA-300")]:
        doc = comp.register_document(
            ComplianceDocCreate(
                supplier_id=sup.id,
                doc_type=doc_type,  # type: ignore[arg-type]
                document_number=num,
                issued_date=today - timedelta(days=30),
                expiry_date=today + timedelta(days=15),
            )
        )
        comp.verify_document(doc.id, ComplianceDocVerify(status="verified", verified_by="Compliance Officer"))

    readiness = comp.onboarding_readiness(sup.id)
    assert readiness.is_approved_for_procurement is True
    assert readiness.readiness_score_pct == 100.0
    assert len(comp.list_expiring_documents(within_days=20)) >= 3

    rebates = RebateSettlementService(db_session)
    ag = rebates.create_agreement(
        RebateAgreementCreate(
            supplier_id=sup.id,
            tier_threshold_amount=Decimal("5000.00"),
            rebate_pct=Decimal("4.00"),
            period_start=today - timedelta(days=10),
            period_end=today + timedelta(days=80),
        )
    )
    rebates.accrue_spend(ag.id, Decimal("3000.00"))
    assert ag.rebate_earned == Decimal("0.00")
    rebates.accrue_spend(ag.id, Decimal("3000.00"))
    assert ag.rebate_earned == Decimal("240.00")
    settled = rebates.settle_agreement(ag.id)
    assert settled.status == "settled"


def test_quality_control_api_endpoints(api_client: TestClient) -> None:
    """Verify /api/v1/quality-control endpoints end-to-end."""
    tok = api_client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    sup_id = api_client.post(
        "/api/v1/suppliers", json={"code": "SUP-QC-API", "name": "API QC Supplier"}, headers=headers
    ).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-QC-API", "name": "API QC Widget", "purchase_price": "20.00", "selling_price": "45.00"},
        headers=headers,
    ).json()["id"]

    resp = api_client.post(
        "/api/v1/quality-control/lots",
        json={"product_id": prod_id, "warehouse_id": wh_id, "supplier_id": sup_id, "sample_size": 20},
        headers=headers,
    )
    assert resp.status_code == 201
    lot_id = resp.json()["id"]

    submit_resp = api_client.post(
        f"/api/v1/quality-control/lots/{lot_id}/submit",
        json={"inspected_qty": 20, "passed_qty": 20, "failed_qty": 0, "quarantined_qty": 0},
        headers=headers,
    )
    assert submit_resp.status_code == 200
    assert submit_resp.json()["disposition"] == "released"

    sc_resp = api_client.get(f"/api/v1/quality-control/suppliers/{sup_id}/scorecard", headers=headers)
    assert sc_resp.status_code == 200
    assert sc_resp.json()["quality_grade"] == "A"

    comp_resp = api_client.post(
        "/api/v1/quality-control/compliance-docs",
        json={
            "supplier_id": sup_id,
            "doc_type": "tax_cert",
            "document_number": "TAX-API-1",
            "issued_date": str(date.today()),
            "expiry_date": str(date.today() + timedelta(days=10)),
        },
        headers=headers,
    )
    assert comp_resp.status_code == 201
    doc_id = comp_resp.json()["id"]
    assert (
        api_client.post(
            f"/api/v1/quality-control/compliance-docs/{doc_id}/verify",
            json={"status": "verified", "verified_by": "QA Lead"},
            headers=headers,
        ).status_code
        == 200
    )
    assert api_client.get(f"/api/v1/quality-control/suppliers/{sup_id}/readiness", headers=headers).status_code == 200

    reb_resp = api_client.post(
        "/api/v1/quality-control/rebates",
        json={
            "supplier_id": sup_id,
            "tier_threshold_amount": "1000.00",
            "rebate_pct": "5.00",
            "period_start": str(date.today()),
            "period_end": str(date.today() + timedelta(days=30)),
        },
        headers=headers,
    )
    assert reb_resp.status_code == 201
    reb_id = reb_resp.json()["id"]
    acc_resp = api_client.post(
        f"/api/v1/quality-control/rebates/{reb_id}/accrue",
        json={"spend_amount": "1500.00"},
        headers=headers,
    )
    assert acc_resp.status_code == 200
    assert Decimal(acc_resp.json()["rebate_earned"]) == Decimal("75.00")
    assert api_client.post(f"/api/v1/quality-control/rebates/{reb_id}/settle", headers=headers).status_code == 200
