"""Unit and API tests for Phase 4 Inventory Intelligence engines."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Supplier
from stockmaster.schemas.procurement_ext import LeadTimeLogCreate
from stockmaster.services.intelligence.lead_time_forecaster import (
    DeadStockDispositionEngine,
    LeadTimeForecaster,
)
from stockmaster.services.intelligence.risk_stockout import PredictiveStockoutEngine
from stockmaster.services.intelligence.turnover_optimizer import InventoryTurnoverAnalyzer
from stockmaster.services.lead_time_service import SupplierLeadTimeService


def test_p4_intelligence_engines(db_session: Session) -> None:
    """Verify predictive stockout risk, turnover/DIO, EWMA lead-time forecast, and dead stock plan."""
    seed_sample_data(db_session)

    risks = PredictiveStockoutEngine(db_session).analyze_stockout_risk(lookback_days=60)
    assert len(risks) == 10
    assert all(0.0 <= r["risk_score"] <= 100.0 for r in risks)

    turnover = InventoryTurnoverAnalyzer(db_session).analyze(period_days=365)
    assert len(turnover["items"]) == 10
    assert turnover["total_inventory_value"] > 0

    sup = db_session.query(Supplier).first()
    assert sup is not None
    lt_svc = SupplierLeadTimeService(db_session)
    lt_svc.record_lead_time(LeadTimeLogCreate(supplier_id=sup.id, expected_days=5, actual_days=5))
    lt_svc.record_lead_time(LeadTimeLogCreate(supplier_id=sup.id, expected_days=5, actual_days=8))

    fc = LeadTimeForecaster(db_session).forecast_supplier(sup.id)
    assert fc["observations"] == 2
    assert fc["forecast_lead_time_days"] > 5.0

    disp = DeadStockDispositionEngine(db_session).generate_disposition_plan(days=90)
    assert disp["dead_sku_count"] >= 1
    assert disp["total_tied_up_capital"] > 0


def test_p4_intelligence_api(api_client: TestClient) -> None:
    """Verify /intelligence-pro endpoints."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    sup_id = api_client.post("/api/v1/suppliers", json={"code": "S-P4", "name": "P4 Sup"}, headers=headers).json()["id"]
    api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-P4-1", "name": "P4 Item", "purchase_price": "20.00", "selling_price": "40.00"},
        headers=headers,
    )

    assert api_client.get("/api/v1/intelligence-pro/stockout-risk", headers=headers).status_code == 200
    assert api_client.get("/api/v1/intelligence-pro/turnover", headers=headers).status_code == 200
    assert api_client.get(f"/api/v1/intelligence-pro/lead-time-forecast/{sup_id}", headers=headers).status_code == 200
    assert api_client.get("/api/v1/intelligence-pro/dead-stock-disposition", headers=headers).status_code == 200
