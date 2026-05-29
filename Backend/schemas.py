from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    preview: list[dict[str, Any]] = Field(default_factory=list)
    total_rows: int
    cleaned_rows: int
    dropped_rows: int
    warnings: list[str] = Field(default_factory=list)


class KPIResponse(BaseModel):
    total_revenue: float = 0.0
    total_profit: float = 0.0
    total_products: int = 0
    avg_profit_margin: float = 0.0


class DashboardResponse(BaseModel):
    kpis: KPIResponse
    sales_trend: list[dict[str, Any]] = Field(default_factory=list)
    top_products: list[dict[str, Any]] = Field(default_factory=list)
    low_performing_products: list[dict[str, Any]] = Field(default_factory=list)
    category_distribution: list[dict[str, Any]] = Field(default_factory=list)
    dead_stock: list[dict[str, Any]] = Field(default_factory=list)
    insights: list[str] = Field(default_factory=list)


class ReportResponse(BaseModel):
    generated_at: str
    row_count: int
    kpis: KPIResponse
    aggregated_data: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    dead_stock: list[dict[str, Any]] = Field(default_factory=list)
    low_performing_products: list[dict[str, Any]] = Field(default_factory=list)


class StructuredDecisionResponse(BaseModel):
    decision: str
    insights: str
    data_used: list[str] = Field(default_factory=list)


class PriceTrendPoint(BaseModel):
    date: str
    market_price: float


class PriceTrendResponse(StructuredDecisionResponse):
    product_id: str
    current_price: float = 0.0
    average_price: float = 0.0
    trend: str
    change_percent: float = 0.0
    history: list[PriceTrendPoint] = Field(default_factory=list)


class SupplierOption(BaseModel):
    supplier_id: int
    supplier_name: str
    rating: float = 0.0
    unit_price: float = 0.0
    currency: str = "INR"
    effective_date: str
    contact_info: str | None = None


class SupplierRecommendationResponse(StructuredDecisionResponse):
    product_id: str
    best_supplier: SupplierOption | None = None
    supplier_options: list[SupplierOption] = Field(default_factory=list)


class RecommendationResponse(StructuredDecisionResponse):
    product_id: str
    action: str
    reason: str
    confidence: float = 0.0
    stock_analysis: dict[str, Any] = Field(default_factory=dict)
    price_trend_analysis: dict[str, Any] = Field(default_factory=dict)
    forecast: dict[str, Any] = Field(default_factory=dict)
    supplier: SupplierOption | None = None


class PurchaseDecisionRequest(BaseModel):
    product_id: str
    quantity: float = Field(default=1.0, gt=0)
    preferred_action: str | None = None
    notes: str | None = None


class PurchaseDecisionResponse(RecommendationResponse):
    purchase_id: int


class SimulatedMarketDataPoint(BaseModel):
    product: str
    date: str
    price: float


class MarketSimulationResponse(BaseModel):
    days: int
    products: list[str] = Field(default_factory=list)
    generated_records: int = 0
    ingested_records: int = 0
    source: str
    preview: list[SimulatedMarketDataPoint] = Field(default_factory=list)
