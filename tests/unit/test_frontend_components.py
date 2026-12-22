"""Unit tests for Streamlit Plotly chart builders and StockMasterAPIClient."""

from __future__ import annotations

import httpx

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.components.charts import (
    build_category_distribution_chart,
    build_forecast_chart,
    build_monthly_trends_chart,
    build_warehouse_utilization_chart,
)


def test_plotly_chart_builders_with_data_and_empty() -> None:
    """Verify Plotly figures build cleanly for both empty and populated datasets."""
    assert build_monthly_trends_chart([]).layout.title.text is not None
    fig1 = build_monthly_trends_chart(
        [{"month": "2026-12", "sales": 1500.0, "purchases": 800.0, "net_margin": 700.0}]
    )
    assert len(fig1.data) == 3

    assert build_category_distribution_chart([]).layout.title.text is not None
    fig2 = build_category_distribution_chart([{"category": "Electronics", "value": 5000.0}])
    assert len(fig2.data) == 1

    assert build_warehouse_utilization_chart([]).layout.title.text is not None
    fig3 = build_warehouse_utilization_chart(
        [{"warehouse_name": "Main Hub", "utilization_percent": 42.5}]
    )
    assert len(fig3.data) == 1

    assert build_forecast_chart({}).layout.title.text is not None
    fig4 = build_forecast_chart(
        {
            "product_name": "Scanner",
            "forecast": [
                {"period_label": "2026-12-23", "predicted_units": 5.0, "lower_bound": 3.0, "upper_bound": 7.0}
            ],
        }
    )
    assert len(fig4.data) == 3


def test_api_client_headers_and_error_handling() -> None:
    """Verify APIClient header construction and JSON/text error parsing."""
    client = StockMasterAPIClient(base_url="http://127.0.0.1:8000/", token="tok123")
    assert client.base_url == "http://127.0.0.1:8000"
    headers = client._headers()
    assert headers["Authorization"] == "Bearer tok123"

    ok_resp = httpx.Response(
        200,
        json={"status": "ok"},
        headers={"content-type": "application/json"},
    )
    assert client._handle_response(ok_resp) == {"status": "ok"}

    no_content = httpx.Response(204)
    assert client._handle_response(no_content) is None

    err_resp = httpx.Response(
        400,
        json={"message": "Bad request"},
        headers={"content-type": "application/json"},
    )
    try:
        client._handle_response(err_resp)
        raise AssertionError("Expected APIClientError")
    except APIClientError as exc:
        assert exc.status_code == 400
        assert "Bad request" in exc.message
