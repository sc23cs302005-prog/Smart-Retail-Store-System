from __future__ import annotations

from datetime import timedelta
from typing import Any

import pandas as pd

from database import add_market_price, fetch_market_prices, fetch_product_transactions
from services.data_simulator import ingest_simulated_market_data
from services.vendor_memory import store_memory


def sync_market_prices_from_transactions(df: pd.DataFrame) -> None:
    if df.empty:
        return

    market_df = (
        df.assign(date=df["date"].dt.strftime("%Y-%m-%d"))
        .groupby(["product_name", "date"], as_index=False)
        .agg(market_price=("cost_price", "mean"))
    )

    for row in market_df.itertuples(index=False):
        product_id = str(row.product_name).strip()
        captured_date = str(row.date)
        market_price = float(row.market_price or 0)
        if not product_id or market_price <= 0:
            continue
        add_market_price(
            product_id=product_id,
            market_price=market_price,
            source="upload_cost_price",
            captured_date=captured_date,
        )


def _maybe_seed_prices_from_transactions(product_id: str) -> None:
    history = fetch_market_prices(product_id)
    if history:
        return

    product_df = fetch_product_transactions(product_id)
    if product_df.empty:
        ingest_simulated_market_data(
            days=90,
            products=[product_id],
            source="simulated_market_fallback",
        )
        return

    seed_df = (
        product_df.assign(date=product_df["date"].dt.strftime("%Y-%m-%d"))
        .groupby("date", as_index=False)
        .agg(market_price=("cost_price", "mean"))
    )

    for row in seed_df.itertuples(index=False):
        add_market_price(
            product_id=product_id,
            market_price=float(row.market_price or 0),
            source="historical_inference",
            captured_date=str(row.date),
        )


def get_price_history(product_id: str, days: int = 60) -> list[dict[str, Any]]:
    normalized_product = product_id.strip()
    if not normalized_product:
        return []

    _maybe_seed_prices_from_transactions(normalized_product)

    history = fetch_market_prices(normalized_product, limit=max(days * 3, 120))
    if not history:
        return []

    history_df = pd.DataFrame(history)
    history_df["captured_date"] = pd.to_datetime(history_df["captured_date"], errors="coerce")
    history_df = history_df.dropna(subset=["captured_date"])

    if history_df.empty:
        return []

    max_date = history_df["captured_date"].max()
    start_date = max_date - timedelta(days=max(int(days), 1))
    window_df = history_df[history_df["captured_date"] >= start_date].copy()
    window_df = window_df.sort_values("captured_date")

    return [
        {
            "date": row.captured_date.strftime("%Y-%m-%d"),
            "market_price": round(float(row.market_price or 0), 2),
        }
        for row in window_df.itertuples(index=False)
    ]


def get_price_trend(product_id: str) -> dict[str, Any]:
    history = get_price_history(product_id=product_id, days=60)
    if not history:
        return {
            "product_id": product_id,
            "current_price": 0.0,
            "average_price": 0.0,
            "trend": "FLAT",
            "change_percent": 0.0,
            "history": [],
            "price_spike_alert": False,
            "insight": "No market price history found for this product yet.",
        }

    price_series = [float(point["market_price"]) for point in history]
    first_price = price_series[0]
    current_price = price_series[-1]
    average_price = sum(price_series) / len(price_series)

    if first_price > 0:
        change_percent = ((current_price - first_price) / first_price) * 100
    else:
        change_percent = 0.0

    if change_percent >= 3:
        trend = "UP"
    elif change_percent <= -3:
        trend = "DOWN"
    else:
        trend = "FLAT"

    spike_alert = current_price > (average_price * 1.15)
    insight = (
        f"Price trend is {trend} with {change_percent:.2f}% change over recent history."
        f" Current vs average: {current_price:.2f} vs {average_price:.2f}."
    )

    store_memory(
        memory_type="price_trend",
        product_id=product_id,
        content=insight,
        tags=["price", "trend", trend.lower(), product_id],
    )

    return {
        "product_id": product_id,
        "current_price": round(current_price, 2),
        "average_price": round(average_price, 2),
        "trend": trend,
        "change_percent": round(change_percent, 2),
        "history": history,
        "price_spike_alert": spike_alert,
        "insight": insight,
    }
