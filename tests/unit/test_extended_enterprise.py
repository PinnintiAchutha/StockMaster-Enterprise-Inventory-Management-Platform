"""Unit tests for MultiEchelonBalancer, MarginOptimizer, SupplierScorecard, BulkImporter, Compliance, and Benchmark."""

from __future__ import annotations

from sqlalchemy.orm import Session

from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Product, Warehouse
from stockmaster.services.compliance_service import ComplianceDiagnosticsService
from stockmaster.services.importers.bulk_importer import BulkDataImporter
from stockmaster.services.intelligence.multi_echelon import MultiEchelonBalancer
from stockmaster.services.intelligence.price_margin import MarginOptimizer
from stockmaster.services.intelligence.supplier_scorecard import SupplierScorecardEngine
from stockmaster.utils.benchmark_generator import generate_benchmark_catalog


def test_extended_intelligence_and_compliance(db_session: Session) -> None:
    """Verify multi-echelon balancing, margin optimization, supplier scorecards, and compliance audit."""
    seed_sample_data(db_session)

    rebal = MultiEchelonBalancer(db_session).recommend_rebalancing()
    assert isinstance(rebal, list)

    margins = MarginOptimizer(db_session).analyze_catalog_margins(min_target_margin_pct=25.0)
    assert len(margins["items"]) == 10
    assert margins["average_margin_percent"] > 0

    prod = db_session.query(Product).first()
    assert prod is not None
    sim = MarginOptimizer(db_session).simulate_discount_impact(
        prod.id, discount_percent=10.0, expected_volume_lift_percent=30.0
    )
    assert "net_profit_delta" in sim

    scorecards = SupplierScorecardEngine(db_session).generate_scorecards()
    assert len(scorecards) == 3
    assert all(0 <= s["composite_score"] <= 100 for s in scorecards)

    audit = ComplianceDiagnosticsService(db_session).run_integrity_audit()
    assert audit["status"] == "PASS"
    assert audit["issues_found"] == 0

    rbac = ComplianceDiagnosticsService(db_session).audit_rbac_matrix()
    assert len(rbac) == 8


def test_bulk_importers_and_benchmark_generator(db_session: Session) -> None:
    """Verify CSV bulk importers and deterministic benchmark catalog generator."""
    importer = BulkDataImporter(db_session)

    cat_csv = b"code,name,description\nIMP-CAT,Imported Category,Test\n"
    res_cat = importer.import_categories(cat_csv, ".csv")
    assert res_cat["created"] == 1

    br_csv = b"code,name,country\nIMP-BR,Imported Brand,USA\n"
    res_br = importer.import_brands(br_csv, ".csv")
    assert res_br["created"] == 1

    sup_csv = b"code,name,email,city\nIMP-SUP,Imported Supplier,sup@example.com,Austin\n"
    res_sup = importer.import_suppliers(sup_csv, ".csv")
    assert res_sup["created"] == 1

    cust_csv = b"code,name,customer_type,city\nIMP-CUST,Imported Customer,business,Miami\n"
    res_cust = importer.import_customers(cust_csv, ".csv")
    assert res_cust["created"] == 1

    bm = generate_benchmark_catalog(db_session, num_products=15, seed=123)
    assert bm["products_created"] == 15
    assert bm["movements_created"] >= 15

    wh = db_session.query(Warehouse).first()
    assert wh is not None
    stock_csv = f"sku,warehouse_code,quantity,unit_cost\nSKU-BM-0001,{wh.code},25,12.50\n".encode()
    res_stk = importer.import_opening_stock(stock_csv, ".csv")
    assert res_stk["applied"] == 1
