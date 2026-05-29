from __future__ import annotations

import io

from fastapi.testclient import TestClient

from database import clear_transactions
from main import app

client = TestClient(app)


def _upload_csv(content: str):
    return client.post(
        "/upload",
        files={"file": ("retail.csv", io.BytesIO(content.encode("utf-8")), "text/csv")},
    )


def setup_function() -> None:
    clear_transactions()


def test_upload_with_mixed_quality_data_and_dashboard() -> None:
    csv_content = """Date,Product Name,Category,Cost Price,Selling Price,Quantity
2026-01-01,Old Chips,Snacks,10,20,5
2026-01-05,Expired Milk,Dairy,20,30,4
2026-03-30,Festival Biscuits,Snacks,8,18,120
2026-03-31,Festival Biscuits,Snacks,8,18,140
2026-03-31,Discount Rice,Grains,60,50,10
,Broken Entry,Snacks,5,10,5
2026-03-29,Half Data,Beverages,,25,3
2026-03-29,Milk,Dairy,20,,6
2026-03-31,Rice,Grains,40,55,0
"""

    upload_response = _upload_csv(csv_content)
    assert upload_response.status_code == 200

    upload_payload = upload_response.json()
    assert upload_payload["total_rows"] == 9
    assert upload_payload["cleaned_rows"] == 7
    assert upload_payload["dropped_rows"] == 2
    assert len(upload_payload["preview"]) == 7

    dashboard_response = client.get("/dashboard")
    assert dashboard_response.status_code == 200

    dashboard_payload = dashboard_response.json()
    assert dashboard_payload["kpis"]["total_revenue"] > 0
    assert dashboard_payload["kpis"]["total_profit"] != 0

    dead_stock_products = {item["product_name"] for item in dashboard_payload["dead_stock"]}
    assert "Old Chips" in dead_stock_products
    assert "Expired Milk" in dead_stock_products

    insight_text = " ".join(dashboard_payload["insights"])
    assert "Discount Rice" in insight_text
    assert "Festival Biscuits" in insight_text

    report_response = client.get("/report")
    assert report_response.status_code == 200

    report_payload = report_response.json()
    assert report_payload["row_count"] == 7
    assert "sales_trend" in report_payload["aggregated_data"]
    assert "category_distribution" in report_payload["aggregated_data"]


def test_vendor_intelligence_endpoints() -> None:
    csv_content = """Date,Product Name,Category,Cost Price,Selling Price,Quantity
2026-04-01,Rice,Grains,45,60,20
2026-04-02,Rice,Grains,46,62,22
2026-04-03,Rice,Grains,47,64,25
2026-04-04,Rice,Grains,48,65,24
2026-04-05,Rice,Grains,49,66,28
2026-04-06,Rice,Grains,50,67,30
2026-04-07,Rice,Grains,52,69,34
"""

    upload_response = _upload_csv(csv_content)
    assert upload_response.status_code == 200

    recommendation_response = client.get("/recommendation/Rice")
    assert recommendation_response.status_code == 200
    recommendation_payload = recommendation_response.json()
    assert recommendation_payload["action"] in {"BUY", "HOLD", "DELAY"}
    assert recommendation_payload["decision"] in {"BUY", "HOLD", "DELAY"}
    assert isinstance(recommendation_payload["data_used"], list)

    trend_response = client.get("/price-trend/Rice")
    assert trend_response.status_code == 200
    trend_payload = trend_response.json()
    assert trend_payload["product_id"] == "Rice"
    assert trend_payload["trend"] in {"UP", "DOWN", "FLAT"}

    supplier_response = client.get("/best-supplier/Rice")
    assert supplier_response.status_code == 200
    supplier_payload = supplier_response.json()
    assert supplier_payload["decision"] in {"BUY", "HOLD", "DELAY"}
    assert isinstance(supplier_payload["supplier_options"], list)

    decision_response = client.post(
        "/purchase-decision",
        json={
            "product_id": "Rice",
            "quantity": 25,
            "notes": "Test decision execution",
        },
    )
    assert decision_response.status_code == 200
    decision_payload = decision_response.json()
    assert decision_payload["purchase_id"] > 0
    assert decision_payload["action"] in {"BUY", "HOLD", "DELAY"}
    assert decision_payload["decision"] in {"BUY", "HOLD", "DELAY"}


def test_market_simulation_pipeline_feeds_trend_and_recommendation() -> None:
    simulation_response = client.post("/market/simulate?days=45")
    assert simulation_response.status_code == 200

    simulation_payload = simulation_response.json()
    assert simulation_payload["generated_records"] == 45 * 4
    assert simulation_payload["ingested_records"] == 45 * 4
    assert set(simulation_payload["products"]) == {"onion", "rice", "wheat", "tomato"}
    assert len(simulation_payload["preview"]) > 0

    trend_response = client.get("/price-trend/onion")
    assert trend_response.status_code == 200

    trend_payload = trend_response.json()
    assert trend_payload["product_id"] == "onion"
    assert trend_payload["current_price"] > 0
    assert len(trend_payload["history"]) >= 30

    recommendation_response = client.get("/recommendation/onion")
    assert recommendation_response.status_code == 200

    recommendation_payload = recommendation_response.json()
    assert recommendation_payload["price_trend_analysis"]["current_price"] > 0
    assert recommendation_payload["forecast"]["price"]["forecast_value"] > 0


def test_price_trend_uses_simulation_fallback_when_data_is_missing() -> None:
    trend_response = client.get("/price-trend/wheat")
    assert trend_response.status_code == 200

    trend_payload = trend_response.json()
    assert trend_payload["product_id"] == "wheat"
    assert trend_payload["current_price"] > 0
    assert len(trend_payload["history"]) > 0


def test_upload_empty_file_returns_400() -> None:
    response = client.post(
        "/upload",
        files={"file": ("empty.csv", io.BytesIO(b""), "text/csv")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_upload_with_missing_required_columns_returns_400() -> None:
    invalid_csv_content = """Date,Category,Cost Price,Selling Price,Quantity
2026-03-01,Snacks,10,20,5
"""

    response = _upload_csv(invalid_csv_content)
    assert response.status_code == 400
    assert "missing required columns" in response.json()["detail"].lower()
