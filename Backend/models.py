from dataclasses import dataclass

# New primary table name for the vendor context.
TABLE_NAME = "vendor_transactions"

# Backward compatibility for older local databases.
LEGACY_TABLE_NAME = "retail_transactions"

SUPPLIER_TABLE_NAME = "suppliers"
SUPPLIER_PRICE_TABLE_NAME = "supplier_prices"
MARKET_PRICE_TABLE_NAME = "market_prices"
PURCHASE_HISTORY_TABLE_NAME = "purchase_history"
FORECAST_TABLE_NAME = "forecast_data"
VENDOR_MEMORY_TABLE_NAME = "vendor_memory"

DB_COLUMNS = [
    "date",
    "product_name",
    "category",
    "cost_price",
    "selling_price",
    "quantity",
    "revenue",
    "profit",
    "profit_margin",
]


@dataclass(slots=True)
class VendorTransactionRecord:
    date: str
    product_name: str
    category: str
    cost_price: float
    selling_price: float
    quantity: float
    revenue: float
    profit: float
    profit_margin: float


# Alias retained so existing imports do not break.
RetailRecord = VendorTransactionRecord


@dataclass(slots=True)
class Supplier:
    id: int
    supplier_name: str
    contact_info: str | None
    rating: float
    created_at: str


@dataclass(slots=True)
class SupplierPrice:
    id: int
    supplier_id: int
    product_id: str
    unit_price: float
    currency: str
    effective_date: str


@dataclass(slots=True)
class MarketPrice:
    id: int
    product_id: str
    market_price: float
    source: str
    captured_date: str
    created_at: str


@dataclass(slots=True)
class PurchaseHistory:
    id: int
    product_id: str
    supplier_id: int | None
    quantity: float
    unit_price: float
    decision: str
    reason: str
    confidence: float
    purchased_at: str


@dataclass(slots=True)
class ForecastData:
    id: int
    product_id: str
    forecast_type: str
    forecast_value: float
    horizon_days: int
    generated_at: str
    metadata: str | None
