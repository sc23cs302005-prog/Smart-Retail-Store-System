from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from database import (
    add_supplier_price,
    fetch_product_transactions,
    fetch_supplier_prices,
    upsert_supplier,
)
from services.vendor_memory import store_memory

_DEFAULT_SUPPLIERS = [
    {"name": "Prime Agro Wholesale", "contact": "prime-agro@example.com", "rating": 4.6, "price_adjustment": -0.03},
    {"name": "Metro Supply Chain", "contact": "metro-supply@example.com", "rating": 4.3, "price_adjustment": 0.0},
    {"name": "Value Source Distributors", "contact": "value-source@example.com", "rating": 4.0, "price_adjustment": 0.04},
]


def _safe_price(value: float) -> float:
    return round(max(float(value), 0.01), 2)


def _seed_product_supplier_prices(product_id: str, reference_price: float) -> None:
    existing = fetch_supplier_prices(product_id)
    if existing:
        return

    effective_date = date.today().isoformat()
    for seed in _DEFAULT_SUPPLIERS:
        supplier_id = upsert_supplier(
            supplier_name=seed["name"],
            contact_info=seed["contact"],
            rating=float(seed["rating"]),
        )
        adjusted_price = _safe_price(reference_price * (1 + float(seed["price_adjustment"])))
        add_supplier_price(
            supplier_id=supplier_id,
            product_id=product_id,
            unit_price=adjusted_price,
            currency="INR",
            effective_date=effective_date,
        )


def bootstrap_supplier_prices_from_transactions(df: pd.DataFrame) -> None:
    if df.empty:
        return

    grouped = (
        df.groupby("product_name", as_index=False)
        .agg(avg_cost_price=("cost_price", "mean"))
        .sort_values("product_name")
    )

    for row in grouped.itertuples(index=False):
        product_id = str(row.product_name).strip()
        if not product_id:
            continue
        reference_price = float(row.avg_cost_price or 0)
        if reference_price <= 0:
            continue
        _seed_product_supplier_prices(product_id=product_id, reference_price=reference_price)


def list_supplier_prices(product_id: str) -> list[dict[str, Any]]:
    normalized_product = product_id.strip()
    if not normalized_product:
        return []

    supplier_prices = fetch_supplier_prices(normalized_product)
    if supplier_prices:
        return supplier_prices

    product_df = fetch_product_transactions(normalized_product)
    if product_df.empty:
        return []

    inferred_price = float(product_df["cost_price"].tail(14).mean())
    if inferred_price > 0:
        _seed_product_supplier_prices(product_id=normalized_product, reference_price=inferred_price)

    return fetch_supplier_prices(normalized_product)


def get_best_supplier(product_id: str) -> dict[str, Any] | None:
    supplier_prices = list_supplier_prices(product_id)
    if not supplier_prices:
        return None

    prices = [float(item.get("unit_price", 0) or 0) for item in supplier_prices]
    min_price = min(prices)
    max_price = max(prices)
    price_span = max(max_price - min_price, 0.0001)

    def supplier_score(supplier_item: dict[str, Any]) -> float:
        unit_price = float(supplier_item.get("unit_price", 0) or 0)
        rating = float(supplier_item.get("rating", 0) or 0)
        normalized_price = 1 - ((unit_price - min_price) / price_span)
        normalized_rating = min(max(rating / 5.0, 0.0), 1.0)
        return (0.65 * normalized_price) + (0.35 * normalized_rating)

    ranked = sorted(supplier_prices, key=supplier_score, reverse=True)
    best = ranked[0]

    reason = (
        f"Selected {best.get('supplier_name')} for product {product_id} due to strong"
        f" price-rating balance (price {best.get('unit_price')} {best.get('currency', 'INR')},"
        f" rating {best.get('rating')})."
    )
    store_memory(
        memory_type="supplier_performance",
        product_id=product_id,
        content=reason,
        tags=["supplier", "price", "rating", product_id],
    )

    return {
        "best_supplier": best,
        "supplier_options": ranked,
        "reason": reason,
    }
