from __future__ import annotations

from typing import Any

from database import fetch_product_transactions, fetch_transactions
from services.forecasting_service import predict_demand, predict_price_trend
from services.market_price_service import get_price_trend
from services.supplier_manager import get_best_supplier
from services.vendor_memory import hybrid_retrieve, store_memory


_ALLOWED_ACTIONS = {"BUY", "HOLD", "DELAY"}


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(value, upper))


def _structured_payload(
    decision: str,
    insights: str,
    data_used: list[str],
    action: str,
    reason: str,
    confidence: float,
    **extras: Any,
) -> dict[str, Any]:
    normalized_action = (action or "HOLD").upper()
    if normalized_action not in _ALLOWED_ACTIONS:
        normalized_action = "HOLD"

    return {
        "decision": decision,
        "insights": insights,
        "data_used": data_used,
        "action": normalized_action,
        "reason": reason,
        "confidence": round(float(_clamp(confidence, 0.0, 1.0)), 2),
        **extras,
    }


def analyze_stock(product_id: str) -> dict[str, Any]:
    product_df = fetch_product_transactions(product_id)
    if product_df.empty:
        return {
            "product_id": product_id,
            "records": 0,
            "recent_avg_usage": 0.0,
            "baseline_avg_usage": 0.0,
            "demand_growth_ratio": 0.0,
            "days_since_last_sale": None,
            "low_stock_alert": False,
            "dead_stock_alert": False,
            "status": "UNKNOWN",
            "insight": "No stock movement history available.",
        }

    daily_usage = (
        product_df.groupby(product_df["date"].dt.floor("D"), as_index=False)
        .agg(quantity=("quantity", "sum"))
        .sort_values("date")
    )

    recent = daily_usage["quantity"].tail(7)
    baseline = daily_usage["quantity"].iloc[-14:-7]
    recent_avg = float(recent.mean() if not recent.empty else 0)
    baseline_avg = float(baseline.mean() if not baseline.empty else recent_avg)

    if baseline_avg <= 0:
        demand_growth_ratio = 0.0
    else:
        demand_growth_ratio = (recent_avg - baseline_avg) / baseline_avg

    latest_sale = product_df["date"].max()
    all_tx = fetch_transactions()
    all_latest = all_tx["date"].max() if not all_tx.empty else latest_sale

    if latest_sale is None or all_latest is None:
        days_since_last_sale = 0
    else:
        days_since_last_sale = int((all_latest - latest_sale).days)

    dead_stock_alert = days_since_last_sale > 30
    low_stock_alert = (recent_avg > 0 and demand_growth_ratio > 0.2) or (recent_avg >= 20)

    if dead_stock_alert:
        status = "STALE"
        insight = "Sales have been stale for more than 30 days."
    elif low_stock_alert:
        status = "HIGH_VELOCITY"
        insight = "Stock usage is accelerating and may require procurement soon."
    else:
        status = "STABLE"
        insight = "Stock usage appears stable in recent periods."

    return {
        "product_id": product_id,
        "records": int(len(product_df)),
        "recent_avg_usage": round(recent_avg, 2),
        "baseline_avg_usage": round(baseline_avg, 2),
        "demand_growth_ratio": round(float(demand_growth_ratio), 4),
        "days_since_last_sale": int(days_since_last_sale),
        "low_stock_alert": low_stock_alert,
        "dead_stock_alert": dead_stock_alert,
        "status": status,
        "insight": insight,
    }


def analyze_price_trends(product_id: str) -> dict[str, Any]:
    return get_price_trend(product_id)


def suggest_supplier(product_id: str) -> dict[str, Any] | None:
    return get_best_supplier(product_id)


def recommend_purchase(product_id: str) -> dict[str, Any]:
    stock_analysis = analyze_stock(product_id)
    price_trend = analyze_price_trends(product_id)
    demand_forecast = predict_demand(product_id=product_id, horizon_days=14)
    price_forecast = predict_price_trend(product_id=product_id, horizon_days=14)
    supplier_context = suggest_supplier(product_id)

    memory_hits = hybrid_retrieve(
        query=f"purchase decision {product_id}",
        product_id=product_id,
        tags=["purchase", "supplier", "price", "forecast"],
        limit=3,
    )

    reasons: list[str] = []
    data_used = [
        f"stock_status:{stock_analysis.get('status')}",
        f"price_trend:{price_trend.get('trend')}",
        f"price_change_percent:{price_trend.get('change_percent')}",
        f"forecast_demand:{demand_forecast.get('forecast_value')}",
        f"forecast_price:{price_forecast.get('forecast_value')}",
    ]

    if memory_hits:
        data_used.append(f"memory_hits:{len(memory_hits)}")

    action = "HOLD"
    confidence = 0.60

    if stock_analysis.get("dead_stock_alert"):
        action = "DELAY"
        confidence = 0.84
        reasons.append("Product appears stale with long gap since last sale.")
    elif stock_analysis.get("low_stock_alert"):
        if price_trend.get("trend") == "UP":
            action = "BUY"
            confidence = 0.82
            reasons.append("Stock velocity is high and prices are rising.")
        else:
            action = "BUY"
            confidence = 0.78
            reasons.append("Stock velocity indicates likely near-term stockout risk.")
    elif price_trend.get("trend") == "DOWN":
        action = "DELAY"
        confidence = 0.73
        reasons.append("Prices are trending down; waiting can improve purchase cost.")
    else:
        action = "HOLD"
        confidence = 0.66
        reasons.append("No urgent stock pressure or pricing anomaly detected.")

    # Incorporate demand forecast signals to adjust action/confidence
    demand_trend = demand_forecast.get("trend")
    if demand_trend == "UP":
        action = "BUY"
        confidence = max(confidence, 0.8)
        reasons.append("Demand forecast indicates increasing demand; consider restocking.")
    elif demand_trend == "DOWN":
        # If demand is falling and prices are not rising, prefer delaying or holding
        if price_trend.get("trend") != "UP":
            action = "DELAY"
            confidence = max(confidence, 0.72)
            reasons.append("Demand forecast indicates slowing demand; consider delaying purchase.")

    supplier = supplier_context.get("best_supplier") if supplier_context else None
    if supplier:
        reasons.append(
            f"Preferred supplier: {supplier.get('supplier_name')} at"
            f" {supplier.get('unit_price')} {supplier.get('currency', 'INR')}."
        )
        data_used.append(
            f"supplier:{supplier.get('supplier_name')}:{supplier.get('unit_price')}"
        )

    reason = " ".join(reasons)
    insights = (
        f"Recommended action is {action}. {stock_analysis.get('insight')}"
        f" {price_trend.get('insight')}"
    )

    store_memory(
        memory_type="purchase_decision",
        product_id=product_id,
        content=f"Recommendation for {product_id}: {action}. {reason}",
        tags=["purchase", "decision", action.lower(), product_id],
    )

    return _structured_payload(
        decision=action,
        insights=insights,
        data_used=data_used,
        action=action,
        reason=reason,
        confidence=confidence,
        product_id=product_id,
        stock_analysis=stock_analysis,
        price_trend_analysis=price_trend,
        forecast={
            "demand": demand_forecast,
            "price": price_forecast,
        },
        supplier=supplier,
    )
