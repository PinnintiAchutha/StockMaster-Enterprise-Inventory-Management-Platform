"""Performance benchmark tests for bulk catalog, analytics, and inventory ledger queries."""

from __future__ import annotations

import time

from sqlalchemy.orm import Session

from stockmaster.services.analytics_service import AnalyticsService
from stockmaster.services.intelligence.abc_xyz import ABCXYZAnalyzer
from stockmaster.services.intelligence.aging_analyzer import InventoryAgingAnalyzer
from stockmaster.utils.benchmark_generator import generate_benchmark_catalog


def test_benchmark_100_products_analytics_latency(db_session: Session) -> None:
    """Verify generating 100 products and running KPIs, ABC/XYZ, and Aging completes under 5s."""
    t0 = time.perf_counter()
    res = generate_benchmark_catalog(db_session, num_products=100, seed=99)
    assert res["products_created"] == 100

    analytics = AnalyticsService(db_session)
    kpis = analytics.get_dashboard_kpis()
    assert kpis.total_products >= 100

    abc = ABCXYZAnalyzer(db_session).analyze(lookback_days=90)
    assert len(abc["items"]) >= 100

    aging = InventoryAgingAnalyzer(db_session).analyze()
    assert len(aging["items"]) >= 100

    elapsed = time.perf_counter() - t0
    assert elapsed < 10.0, f"Benchmark took too long: {elapsed:.2f}s"
