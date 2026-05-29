from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from database import add_purchase_history, fetch_available_products
from schemas import (
    MarketSimulationResponse,
    PriceTrendPoint,
    PriceTrendResponse,
    PurchaseDecisionRequest,
    PurchaseDecisionResponse,
    RecommendationResponse,
    SupplierOption,
    SupplierRecommendationResponse,
)
from services.data_simulator import ingest_simulated_market_data
from services.market_price_service import get_price_trend
from services.recommendation_engine import recommend_purchase
from services.supplier_manager import get_best_supplier
from services.vendor_memory import store_memory

router = APIRouter(tags=["vendor-intelligence"])


def _normalize_action(action: str | None) -> str:
    normalized = (action or "").upper().strip()
    if normalized in {"BUY", "HOLD", "DELAY"}:
        return normalized
    return "HOLD"


def _to_supplier_option(payload: dict[str, Any]) -> SupplierOption:
    return SupplierOption(
        supplier_id=int(payload.get("supplier_id", 0) or 0),
        supplier_name=str(payload.get("supplier_name", "Unknown Supplier")),
        rating=float(payload.get("rating", 0) or 0),
        unit_price=float(payload.get("unit_price", 0) or 0),
        currency=str(payload.get("currency", "INR") or "INR"),
        effective_date=str(payload.get("effective_date", "")),
        contact_info=payload.get("contact_info"),
    )


def _parse_products_query(products: str | None) -> list[str] | None:
    if products is None:
        return None

    normalized = [item.strip() for item in products.split(",") if item.strip()]
    return normalized or None


@router.post("/market/simulate", response_model=MarketSimulationResponse)
def simulate_market_data(
    days: int = Query(default=30, ge=1, le=730),
    products: str | None = Query(
        default=None,
        description="Optional comma-separated products. Defaults to onion,rice,wheat,tomato.",
    ),
) -> MarketSimulationResponse:
    result = ingest_simulated_market_data(
        days=days,
        products=_parse_products_query(products),
        source="simulated_market_api",
    )

    if int(result.get("ingested_records", 0) or 0) <= 0:
        raise HTTPException(status_code=400, detail="No simulated market data was ingested.")

    return MarketSimulationResponse(**result)


@router.get("/recommendation/{product_id}", response_model=RecommendationResponse)
def get_recommendation(product_id: str) -> RecommendationResponse:
    normalized_product = product_id.strip()
    if not normalized_product:
        raise HTTPException(status_code=400, detail="product_id is required")

    recommendation = recommend_purchase(normalized_product)
    return RecommendationResponse(**recommendation)


@router.get("/price-trend/{product_id}", response_model=PriceTrendResponse)
def get_price_trend_by_product(product_id: str) -> PriceTrendResponse:
    normalized_product = product_id.strip()
    if not normalized_product:
        raise HTTPException(status_code=400, detail="product_id is required")

    trend_payload = get_price_trend(normalized_product)
    trend = trend_payload.get("trend", "FLAT")

    if trend == "UP":
        decision = "BUY"
    elif trend == "DOWN":
        decision = "DELAY"
    else:
        decision = "HOLD"

    history = [
        PriceTrendPoint(date=point["date"], market_price=float(point["market_price"]))
        for point in trend_payload.get("history", [])
    ]

    return PriceTrendResponse(
        product_id=normalized_product,
        current_price=float(trend_payload.get("current_price", 0) or 0),
        average_price=float(trend_payload.get("average_price", 0) or 0),
        trend=str(trend),
        change_percent=float(trend_payload.get("change_percent", 0) or 0),
        history=history,
        decision=decision,
        insights=str(trend_payload.get("insight", "Price trend analysis generated.")),
        data_used=[
            "market_price_history",
            f"history_points:{len(history)}",
            f"trend:{trend}",
        ],
    )


@router.get("/best-supplier/{product_id}", response_model=SupplierRecommendationResponse)
def get_best_supplier_for_product(product_id: str) -> SupplierRecommendationResponse:
    normalized_product = product_id.strip()
    if not normalized_product:
        raise HTTPException(status_code=400, detail="product_id is required")

    supplier_payload = get_best_supplier(normalized_product)
    if not supplier_payload:
        return SupplierRecommendationResponse(
            product_id=normalized_product,
            best_supplier=None,
            supplier_options=[],
            decision="DELAY",
            insights="No supplier pricing data found for this product yet.",
            data_used=["supplier_prices:0"],
        )

    best_supplier = _to_supplier_option(supplier_payload["best_supplier"])
    options = [_to_supplier_option(option) for option in supplier_payload.get("supplier_options", [])]

    return SupplierRecommendationResponse(
        product_id=normalized_product,
        best_supplier=best_supplier,
        supplier_options=options,
        decision="BUY",
        insights=str(supplier_payload.get("reason", "Supplier ranking generated.")),
        data_used=[
            f"supplier_prices:{len(options)}",
            "supplier_rating",
            "supplier_unit_price",
        ],
    )


@router.post("/purchase-decision", response_model=PurchaseDecisionResponse)
def purchase_decision(payload: PurchaseDecisionRequest) -> PurchaseDecisionResponse:
    product_id = payload.product_id.strip()
    if not product_id:
        raise HTTPException(status_code=400, detail="product_id is required")

    recommendation = recommend_purchase(product_id)
    selected_action = _normalize_action(payload.preferred_action) if payload.preferred_action else recommendation["action"]

    decision_reason = recommendation["reason"]
    if payload.notes:
        decision_reason = f"{decision_reason} Note: {payload.notes.strip()}"

    supplier = recommendation.get("supplier") or {}
    supplier_id = supplier.get("supplier_id")
    unit_price = float(supplier.get("unit_price", 0) or 0)

    if unit_price <= 0:
        unit_price = float(recommendation.get("price_trend_analysis", {}).get("current_price", 0) or 0)

    purchase_id = add_purchase_history(
        product_id=product_id,
        supplier_id=int(supplier_id) if supplier_id else None,
        quantity=float(payload.quantity),
        unit_price=max(unit_price, 0.01),
        decision=selected_action,
        reason=decision_reason,
        confidence=float(recommendation.get("confidence", 0.5) or 0.5),
    )

    store_memory(
        memory_type="purchase_decision",
        product_id=product_id,
        content=f"Executed decision {selected_action} for {product_id}. Reason: {decision_reason}",
        tags=["purchase", "decision", selected_action.lower(), product_id],
    )

    response_payload = {
        **recommendation,
        "action": selected_action,
        "decision": selected_action,
        "reason": decision_reason,
        "purchase_id": purchase_id,
    }
    return PurchaseDecisionResponse(**response_payload)


@router.get("/products", response_model=list[str])
def list_products() -> list[str]:
    """List distinct product names available in uploaded transactions."""
    return fetch_available_products()
