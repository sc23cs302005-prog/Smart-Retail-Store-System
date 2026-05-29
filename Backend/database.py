from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from models import (
    DB_COLUMNS,
    FORECAST_TABLE_NAME,
    LEGACY_TABLE_NAME,
    MARKET_PRICE_TABLE_NAME,
    PURCHASE_HISTORY_TABLE_NAME,
    SUPPLIER_PRICE_TABLE_NAME,
    SUPPLIER_TABLE_NAME,
    TABLE_NAME,
    VENDOR_MEMORY_TABLE_NAME,
)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "smart_retail.db"

_CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    date TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    cost_price REAL NOT NULL,
    selling_price REAL NOT NULL,
    quantity REAL NOT NULL,
    revenue REAL NOT NULL,
    profit REAL NOT NULL,
    profit_margin REAL NOT NULL
)
"""

_CREATE_LEGACY_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {LEGACY_TABLE_NAME} (
    date TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    cost_price REAL NOT NULL,
    selling_price REAL NOT NULL,
    quantity REAL NOT NULL,
    revenue REAL NOT NULL,
    profit REAL NOT NULL,
    profit_margin REAL NOT NULL
)
"""

_CREATE_SUPPLIER_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {SUPPLIER_TABLE_NAME} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_name TEXT NOT NULL UNIQUE,
    contact_info TEXT,
    rating REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

_CREATE_SUPPLIER_PRICE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {SUPPLIER_PRICE_TABLE_NAME} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    unit_price REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    effective_date TEXT NOT NULL,
    UNIQUE (supplier_id, product_id, effective_date),
    FOREIGN KEY (supplier_id) REFERENCES {SUPPLIER_TABLE_NAME}(id)
)
"""

_CREATE_MARKET_PRICE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {MARKET_PRICE_TABLE_NAME} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    market_price REAL NOT NULL,
    source TEXT NOT NULL DEFAULT 'unknown',
    captured_date TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (product_id, captured_date)
)
"""

_CREATE_PURCHASE_HISTORY_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {PURCHASE_HISTORY_TABLE_NAME} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    supplier_id INTEGER,
    quantity REAL NOT NULL,
    unit_price REAL NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    confidence REAL NOT NULL,
    purchased_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (supplier_id) REFERENCES {SUPPLIER_TABLE_NAME}(id)
)
"""

_CREATE_FORECAST_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {FORECAST_TABLE_NAME} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    forecast_type TEXT NOT NULL,
    forecast_value REAL NOT NULL,
    horizon_days INTEGER NOT NULL,
    generated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata TEXT
)
"""

_CREATE_VENDOR_MEMORY_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {VENDOR_MEMORY_TABLE_NAME} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_type TEXT NOT NULL,
    product_id TEXT,
    content TEXT NOT NULL,
    tags TEXT NOT NULL,
    embedding TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def _table_exists(connection: sqlite3.Connection, table_name: str) -> bool:
    row = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _ensure_vendor_transactions_seeded_from_legacy(connection: sqlite3.Connection) -> None:
    if not _table_exists(connection, LEGACY_TABLE_NAME):
        return

    new_count = int(connection.execute(f"SELECT COUNT(*) FROM {TABLE_NAME}").fetchone()[0])
    if new_count > 0:
        return

    connection.execute(
        f"""
        INSERT INTO {TABLE_NAME} ({', '.join(DB_COLUMNS)})
        SELECT {', '.join(DB_COLUMNS)}
        FROM {LEGACY_TABLE_NAME}
        """
    )


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.execute(_CREATE_TABLE_SQL)
        connection.execute(_CREATE_LEGACY_TABLE_SQL)
        connection.execute(_CREATE_SUPPLIER_TABLE_SQL)
        connection.execute(_CREATE_SUPPLIER_PRICE_TABLE_SQL)
        connection.execute(_CREATE_MARKET_PRICE_TABLE_SQL)
        connection.execute(_CREATE_PURCHASE_HISTORY_TABLE_SQL)
        connection.execute(_CREATE_FORECAST_TABLE_SQL)
        connection.execute(_CREATE_VENDOR_MEMORY_TABLE_SQL)
        _ensure_vendor_transactions_seeded_from_legacy(connection)
        connection.commit()


def replace_transactions(df: pd.DataFrame) -> None:
    init_db()
    safe_df = df.reindex(columns=DB_COLUMNS).copy()
    safe_df["date"] = pd.to_datetime(safe_df["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    with get_connection() as connection:
        connection.execute(f"DELETE FROM {TABLE_NAME}")
        if not safe_df.empty:
            safe_df.to_sql(TABLE_NAME, connection, if_exists="append", index=False)

        # Keep legacy table in sync for backward compatibility.
        connection.execute(f"DELETE FROM {LEGACY_TABLE_NAME}")
        if not safe_df.empty:
            safe_df.to_sql(LEGACY_TABLE_NAME, connection, if_exists="append", index=False)

        connection.commit()


def fetch_transactions() -> pd.DataFrame:
    init_db()
    source_table = TABLE_NAME

    with get_connection() as connection:
        if not _table_exists(connection, source_table) and _table_exists(connection, LEGACY_TABLE_NAME):
            source_table = LEGACY_TABLE_NAME

        query = f"SELECT {', '.join(DB_COLUMNS)} FROM {source_table}"
        df = pd.read_sql_query(query, connection)

    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    numeric_cols = [
        "cost_price",
        "selling_price",
        "quantity",
        "revenue",
        "profit",
        "profit_margin",
    ]
    for column in numeric_cols:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    return df.dropna(subset=["date"]).reset_index(drop=True)


def clear_transactions() -> None:
    init_db()
    with get_connection() as connection:
        connection.execute(f"DELETE FROM {TABLE_NAME}")
        connection.execute(f"DELETE FROM {LEGACY_TABLE_NAME}")
        connection.execute(f"DELETE FROM {SUPPLIER_PRICE_TABLE_NAME}")
        connection.execute(f"DELETE FROM {MARKET_PRICE_TABLE_NAME}")
        connection.execute(f"DELETE FROM {PURCHASE_HISTORY_TABLE_NAME}")
        connection.execute(f"DELETE FROM {FORECAST_TABLE_NAME}")
        connection.execute(f"DELETE FROM {VENDOR_MEMORY_TABLE_NAME}")
        connection.commit()


def fetch_product_transactions(product_id: str) -> pd.DataFrame:
    product_key = product_id.strip().casefold()
    if not product_key:
        return pd.DataFrame(columns=DB_COLUMNS)

    df = fetch_transactions()
    if df.empty:
        return df

    filtered = df[df["product_name"].astype(str).str.casefold() == product_key].copy()
    return filtered.reset_index(drop=True)


def fetch_available_products() -> list[str]:
    """Return a sorted list of unique product names available in transactions."""
    df = fetch_transactions()
    if df.empty:
        return []

    products = df["product_name"].dropna().astype(str).str.strip()
    unique = sorted(list({p for p in products if p}), key=lambda s: s.casefold())
    return unique


def upsert_supplier(supplier_name: str, contact_info: str | None = None, rating: float = 0.0) -> int:
    init_db()
    with get_connection() as connection:
        connection.execute(
            f"""
            INSERT INTO {SUPPLIER_TABLE_NAME} (supplier_name, contact_info, rating)
            VALUES (?, ?, ?)
            ON CONFLICT(supplier_name)
            DO UPDATE SET
                contact_info = COALESCE(excluded.contact_info, {SUPPLIER_TABLE_NAME}.contact_info),
                rating = excluded.rating
            """,
            (supplier_name.strip(), contact_info, float(rating)),
        )
        row = connection.execute(
            f"SELECT id FROM {SUPPLIER_TABLE_NAME} WHERE supplier_name = ?",
            (supplier_name.strip(),),
        ).fetchone()
        connection.commit()

    return int(row["id"]) if row else 0


def update_supplier_rating(supplier_id: int, rating: float) -> None:
    init_db()
    with get_connection() as connection:
        connection.execute(
            f"UPDATE {SUPPLIER_TABLE_NAME} SET rating = ? WHERE id = ?",
            (float(rating), int(supplier_id)),
        )
        connection.commit()


def fetch_suppliers() -> list[dict[str, Any]]:
    init_db()
    with get_connection() as connection:
        rows = connection.execute(
            f"SELECT id, supplier_name, contact_info, rating, created_at FROM {SUPPLIER_TABLE_NAME} ORDER BY rating DESC, supplier_name ASC"
        ).fetchall()

    return [_row_to_dict(row) for row in rows]


def add_supplier_price(
    supplier_id: int,
    product_id: str,
    unit_price: float,
    currency: str = "INR",
    effective_date: str | None = None,
) -> None:
    init_db()
    effective = effective_date or date.today().isoformat()

    with get_connection() as connection:
        connection.execute(
            f"""
            INSERT INTO {SUPPLIER_PRICE_TABLE_NAME} (
                supplier_id,
                product_id,
                unit_price,
                currency,
                effective_date
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(supplier_id, product_id, effective_date)
            DO UPDATE SET
                unit_price = excluded.unit_price,
                currency = excluded.currency
            """,
            (
                int(supplier_id),
                product_id.strip(),
                float(unit_price),
                currency.strip() or "INR",
                effective,
            ),
        )
        connection.commit()


def fetch_supplier_prices(product_id: str) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT
                sp.id,
                sp.product_id,
                sp.unit_price,
                sp.currency,
                sp.effective_date,
                s.id AS supplier_id,
                s.supplier_name,
                s.contact_info,
                s.rating
            FROM {SUPPLIER_PRICE_TABLE_NAME} sp
            INNER JOIN {SUPPLIER_TABLE_NAME} s ON s.id = sp.supplier_id
            WHERE LOWER(sp.product_id) = LOWER(?)
            ORDER BY sp.unit_price ASC, s.rating DESC, sp.effective_date DESC
            """,
            (product_id.strip(),),
        ).fetchall()

    return [_row_to_dict(row) for row in rows]


def add_market_price(
    product_id: str,
    market_price: float,
    source: str = "unknown",
    captured_date: str | None = None,
) -> None:
    init_db()
    day = captured_date or date.today().isoformat()

    with get_connection() as connection:
        connection.execute(
            f"""
            INSERT INTO {MARKET_PRICE_TABLE_NAME} (
                product_id,
                market_price,
                source,
                captured_date
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(product_id, captured_date)
            DO UPDATE SET
                market_price = excluded.market_price,
                source = excluded.source
            """,
            (product_id.strip(), float(market_price), source.strip() or "unknown", day),
        )
        connection.commit()


def fetch_market_prices(product_id: str, limit: int = 120) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT id, product_id, market_price, source, captured_date, created_at
            FROM {MARKET_PRICE_TABLE_NAME}
            WHERE LOWER(product_id) = LOWER(?)
            ORDER BY captured_date DESC
            LIMIT ?
            """,
            (product_id.strip(), int(limit)),
        ).fetchall()

    history = [_row_to_dict(row) for row in rows]
    history.reverse()
    return history


def add_purchase_history(
    product_id: str,
    supplier_id: int | None,
    quantity: float,
    unit_price: float,
    decision: str,
    reason: str,
    confidence: float,
    purchased_at: str | None = None,
) -> int:
    init_db()

    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO {PURCHASE_HISTORY_TABLE_NAME} (
                product_id,
                supplier_id,
                quantity,
                unit_price,
                decision,
                reason,
                confidence,
                purchased_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP))
            """,
            (
                product_id.strip(),
                supplier_id,
                float(quantity),
                float(unit_price),
                decision.strip(),
                reason.strip(),
                float(confidence),
                purchased_at,
            ),
        )
        connection.commit()

    return int(cursor.lastrowid)


def fetch_purchase_history(product_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    init_db()

    query = f"""
        SELECT id, product_id, supplier_id, quantity, unit_price, decision, reason, confidence, purchased_at
        FROM {PURCHASE_HISTORY_TABLE_NAME}
    """
    params: list[Any] = []

    if product_id:
        query += " WHERE LOWER(product_id) = LOWER(?)"
        params.append(product_id.strip())

    query += " ORDER BY purchased_at DESC LIMIT ?"
    params.append(int(limit))

    with get_connection() as connection:
        rows = connection.execute(query, tuple(params)).fetchall()

    return [_row_to_dict(row) for row in rows]


def add_forecast_data(
    product_id: str,
    forecast_type: str,
    forecast_value: float,
    horizon_days: int,
    metadata: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> int:
    init_db()
    metadata_json = json.dumps(metadata or {}, sort_keys=True)

    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO {FORECAST_TABLE_NAME} (
                product_id,
                forecast_type,
                forecast_value,
                horizon_days,
                generated_at,
                metadata
            )
            VALUES (?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP), ?)
            """,
            (
                product_id.strip(),
                forecast_type.strip(),
                float(forecast_value),
                int(horizon_days),
                generated_at,
                metadata_json,
            ),
        )
        connection.commit()

    return int(cursor.lastrowid)


def fetch_latest_forecast(product_id: str, forecast_type: str) -> dict[str, Any] | None:
    init_db()
    with get_connection() as connection:
        row = connection.execute(
            f"""
            SELECT id, product_id, forecast_type, forecast_value, horizon_days, generated_at, metadata
            FROM {FORECAST_TABLE_NAME}
            WHERE LOWER(product_id) = LOWER(?) AND LOWER(forecast_type) = LOWER(?)
            ORDER BY generated_at DESC
            LIMIT 1
            """,
            (product_id.strip(), forecast_type.strip()),
        ).fetchone()

    if row is None:
        return None

    payload = _row_to_dict(row)
    metadata_raw = payload.get("metadata")
    try:
        payload["metadata"] = json.loads(metadata_raw) if metadata_raw else {}
    except json.JSONDecodeError:
        payload["metadata"] = {}
    return payload


def add_vendor_memory(
    memory_type: str,
    product_id: str | None,
    content: str,
    tags: list[str],
    embedding: list[float],
) -> int:
    init_db()

    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            INSERT INTO {VENDOR_MEMORY_TABLE_NAME} (
                memory_type,
                product_id,
                content,
                tags,
                embedding
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                memory_type.strip(),
                product_id.strip() if product_id else None,
                content.strip(),
                json.dumps(tags, sort_keys=True),
                json.dumps(embedding),
            ),
        )
        connection.commit()

    return int(cursor.lastrowid)


def fetch_vendor_memory(
    product_id: str | None = None,
    memory_type: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    init_db()
    query = f"""
        SELECT id, memory_type, product_id, content, tags, embedding, created_at
        FROM {VENDOR_MEMORY_TABLE_NAME}
    """
    params: list[Any] = []
    filters: list[str] = []

    if product_id:
        filters.append("LOWER(product_id) = LOWER(?)")
        params.append(product_id.strip())

    if memory_type:
        filters.append("LOWER(memory_type) = LOWER(?)")
        params.append(memory_type.strip())

    if filters:
        query += " WHERE " + " AND ".join(filters)

    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(int(limit))

    with get_connection() as connection:
        rows = connection.execute(query, tuple(params)).fetchall()

    parsed: list[dict[str, Any]] = []
    for row in rows:
        payload = _row_to_dict(row)
        try:
            payload["tags"] = json.loads(payload.get("tags") or "[]")
        except json.JSONDecodeError:
            payload["tags"] = []

        try:
            payload["embedding"] = json.loads(payload.get("embedding") or "[]")
        except json.JSONDecodeError:
            payload["embedding"] = []

        parsed.append(payload)

    return parsed
