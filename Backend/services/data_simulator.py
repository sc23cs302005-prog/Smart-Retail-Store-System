from __future__ import annotations

import hashlib
import math
import random
from datetime import date, timedelta
from typing import Any, Iterable

from database import add_market_price

_ANCHOR_DATE = date(2024, 1, 1)
_MAX_DAILY_CHANGE = 0.05
_MIN_DAILY_CHANGE = -0.05
_DEFAULT_PRODUCTS = ("onion", "rice", "wheat", "tomato")

_PRODUCT_CONFIG: dict[str, dict[str, float | str]] = {
    "onion": {
        "base_price": 26.0,
        "trend": "UP",
        "daily_drift": 0.0015,
        "volatility": 0.045,
        "seasonal_period": 21.0,
        "seasonal_phase": 0.15,
    },
    "rice": {
        "base_price": 48.0,
        "trend": "STABLE",
        "daily_drift": 0.0002,
        "volatility": 0.026,
        "seasonal_period": 30.0,
        "seasonal_phase": 1.1,
    },
    "wheat": {
        "base_price": 36.0,
        "trend": "DOWN",
        "daily_drift": -0.0012,
        "volatility": 0.032,
        "seasonal_period": 26.0,
        "seasonal_phase": 2.0,
    },
    "tomato": {
        "base_price": 22.0,
        "trend": "UP",
        "daily_drift": 0.0011,
        "volatility": 0.05,
        "seasonal_period": 16.0,
        "seasonal_phase": 2.8,
    },
}


def _deterministic_rng(seed_text: str) -> random.Random:
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(value, upper))


def _normalize_products(products: Iterable[str] | None) -> list[str]:
    if products is None:
        return list(_DEFAULT_PRODUCTS)

    normalized: list[str] = []
    for product in products:
        key = str(product or "").strip().casefold()
        if key and key not in normalized:
            normalized.append(key)
    return normalized


def _fallback_product_config(product: str) -> dict[str, float | str]:
    rng = _deterministic_rng(f"config:{product}")
    trend = rng.choice(["UP", "DOWN", "STABLE"])

    if trend == "UP":
        daily_drift = rng.uniform(0.0007, 0.0016)
    elif trend == "DOWN":
        daily_drift = rng.uniform(-0.0015, -0.0006)
    else:
        daily_drift = rng.uniform(-0.00025, 0.00025)

    return {
        "base_price": rng.uniform(18.0, 68.0),
        "trend": trend,
        "daily_drift": daily_drift,
        "volatility": rng.uniform(0.02, 0.05),
        "seasonal_period": rng.uniform(14.0, 35.0),
        "seasonal_phase": rng.uniform(0.0, math.pi),
    }


def _resolve_product_config(product: str) -> dict[str, float | str]:
    return _PRODUCT_CONFIG.get(product, _fallback_product_config(product))


def _simulate_product_series(product: str, start_date: date, end_date: date) -> list[dict[str, Any]]:
    if end_date < start_date:
        return []

    config = _resolve_product_config(product)
    start_date = max(start_date, _ANCHOR_DATE)

    base_price = float(config["base_price"])
    daily_drift = float(config["daily_drift"])
    volatility = float(config["volatility"])
    seasonal_period = max(float(config["seasonal_period"]), 1.0)
    seasonal_phase = float(config["seasonal_phase"])

    total_days = (end_date - _ANCHOR_DATE).days + 1
    if total_days <= 0:
        return []

    records: list[dict[str, Any]] = []
    current_price = base_price
    prev_change = 0.0

    for day_offset in range(total_days):
        current_day = _ANCHOR_DATE + timedelta(days=day_offset)
        noise_rng = _deterministic_rng(f"noise:{product}:{current_day.isoformat()}")

        stochastic_component = noise_rng.uniform(-volatility, volatility)
        seasonal_component = math.sin((day_offset / seasonal_period) + seasonal_phase) * (volatility * 0.25)
        target_change = daily_drift + stochastic_component + seasonal_component

        # Apply smoothing so day-to-day movement is realistic and avoids sudden spikes.
        smoothed_change = (0.72 * prev_change) + (0.28 * target_change)
        daily_change = _clamp(smoothed_change, _MIN_DAILY_CHANGE, _MAX_DAILY_CHANGE)

        current_price = max(current_price * (1 + daily_change), 0.5)
        prev_change = daily_change

        if current_day >= start_date:
            records.append(
                {
                    "product": product,
                    "date": current_day.isoformat(),
                    "price": round(current_price, 2),
                }
            )

    return records


def _generate_for_products(days: int, products: Iterable[str] | None = None) -> tuple[int, list[str], list[dict[str, Any]]]:
    horizon_days = max(int(days), 1)
    end_date = date.today()
    start_date = end_date - timedelta(days=horizon_days - 1)
    selected_products = _normalize_products(products)

    all_records: list[dict[str, Any]] = []
    for product in selected_products:
        all_records.extend(
            _simulate_product_series(
                product=product,
                start_date=start_date,
                end_date=end_date,
            )
        )

    all_records.sort(key=lambda item: (item["date"], item["product"]))
    return horizon_days, selected_products, all_records


def generate_market_data(days: int = 30) -> list[dict[str, Any]]:
    """
    Returns list of:
    [
      {"product": "onion", "date": "...", "price": 23.5},
      ...
    ]
    """
    _, _, records = _generate_for_products(days=days, products=None)
    return records


def ingest_simulated_market_data(
    days: int = 30,
    products: Iterable[str] | None = None,
    source: str = "simulated_market_v1",
) -> dict[str, Any]:
    horizon_days, selected_products, records = _generate_for_products(days=days, products=products)

    ingested = 0
    for record in records:
        add_market_price(
            product_id=str(record["product"]),
            market_price=float(record["price"]),
            source=source,
            captured_date=str(record["date"]),
        )
        ingested += 1

    return {
        "days": horizon_days,
        "products": selected_products,
        "generated_records": len(records),
        "ingested_records": ingested,
        "source": source,
        "preview": records[-min(10, len(records)) :],
    }