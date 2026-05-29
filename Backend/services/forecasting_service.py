from __future__ import annotations

from typing import Any

from database import add_forecast_data, fetch_product_transactions
from services.market_price_service import get_price_history
from services.vendor_memory import store_memory
import pandas as pd
import numpy as np

# Optional advanced forecasting libraries. If unavailable, code falls back to regression.
try:
    import pmdarima as pm
except Exception:
    pm = None

try:
    from prophet import Prophet
except Exception:
    Prophet = None


def _linear_slope(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0

    x_values = list(range(n))
    x_mean = sum(x_values) / n
    y_mean = sum(values) / n

    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, values))
    denominator = sum((x - x_mean) ** 2 for x in x_values)
    if denominator == 0:
        return 0.0
    return numerator / denominator


def _linear_regression(values: list[float]) -> tuple[float, float]:
    """Return (slope, intercept) for a simple linear regression on the provided values.

    The x values are treated as 0..n-1 where n = len(values).
    """
    n = len(values)
    if n < 2:
        return 0.0, float(values[-1]) if values else 0.0

    x_values = list(range(n))
    x_mean = sum(x_values) / n
    y_mean = sum(values) / n

    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, values))
    denominator = sum((x - x_mean) ** 2 for x in x_values)
    if denominator == 0:
        return 0.0, y_mean

    slope = numerator / denominator
    intercept = y_mean - slope * x_mean
    return float(slope), float(intercept)


def _fit_pmdarima_forecast(values: list[float], horizon_days: int):
    if pm is None or not values:
        return None, None
    try:
        # auto_arima can pick a reasonable order; keep it conservative for speed
        model = pm.auto_arima(
            values,
            seasonal=False,
            error_action="ignore",
            suppress_warnings=True,
            stepwise=True,
            max_p=5,
            max_q=5,
        )
        forecast = model.predict(n_periods=max(int(horizon_days), 1))
        return np.asarray(forecast, dtype=float), model
    except Exception:
        return None, None


def _fit_prophet_forecast(dates: list, values: list[float], horizon_days: int):
    if Prophet is None or not values:
        return None, None
    try:
        df = pd.DataFrame({"ds": pd.to_datetime(dates), "y": list(map(float, values))})
        m = Prophet()
        m.fit(df)
        future = m.make_future_dataframe(periods=max(int(horizon_days), 1), freq="D")
        fcst = m.predict(future)
        preds = fcst["yhat"].tail(max(int(horizon_days), 1)).values.astype(float)
        return preds, m
    except Exception:
        return None, None


def predict_demand(product_id: str, horizon_days: int = 14, model: str = "auto") -> dict[str, Any]:
    product_df = fetch_product_transactions(product_id)
    if product_df.empty:
        return {
            "product_id": product_id,
            "forecast_type": "demand",
            "forecast_value": 0.0,
            "horizon_days": int(horizon_days),
            "avg_daily_demand": 0.0,
            "confidence": 0.25,
            "insight": "Insufficient sales history for demand forecast.",
        }

    daily_demand = (
        product_df.groupby(product_df["date"].dt.floor("D"), as_index=False)
        .agg(quantity=("quantity", "sum"))
        .sort_values("date")
    )
    # Use up to the last 30 days to capture both short and mid-term trends.
    recent_df = daily_demand.tail(30).reset_index(drop=True)
    recent_series = recent_df["quantity"].astype(float)
    avg_daily = float(recent_series.mean() if not recent_series.empty else 0)

    # Default fallback: simple linear regression projection
    slope, intercept = _linear_regression(list(map(float, recent_series.tolist())))
    n = len(recent_series)

    projected_index_mid = n + (max(int(horizon_days), 1) - 1) / 2.0
    projected_daily = intercept + slope * projected_index_mid if n > 0 else avg_daily
    if projected_daily < 0:
        projected_daily = max(avg_daily, 0.0)

    forecast_value = max(projected_daily * max(int(horizon_days), 1), 0.0)

    # Try advanced models when requested or available (auto selects pmdarima first)
    method_used = "regression"
    advanced_meta: dict[str, Any] = {}

    try_models = model == "auto"
    if model in {"pmdarima", "prophet"}:
        try_models = False

    if try_models and pm is not None and len(recent_series) >= 14:
        preds, fitted = _fit_pmdarima_forecast(list(recent_series.tolist()), horizon_days)
        if preds is not None:
            method_used = "pmdarima"
            projected_daily = float(np.mean(preds))
            forecast_value = float(np.sum(preds))
            forecast_value = max(forecast_value, 0.0)
            advanced_meta["pmdarima_order"] = getattr(fitted, "order", None)

    if method_used == "regression" and model in {"auto", "prophet"} and Prophet is not None and len(recent_series) >= 30:
        dates = list(recent_df["date"])
        preds, fitted = _fit_prophet_forecast(dates, list(recent_series.tolist()), horizon_days)
        if preds is not None:
            method_used = "prophet"
            projected_daily = float(np.mean(preds))
            forecast_value = float(np.sum(preds))
            forecast_value = max(forecast_value, 0.0)
            advanced_meta["prophet_fitted"] = True

    # If user specifically requested a model, try and fall back gracefully
    if model == "pmdarima" and method_used != "pmdarima" and pm is not None:
        preds, fitted = _fit_pmdarima_forecast(list(recent_series.tolist()), horizon_days)
        if preds is not None:
            method_used = "pmdarima"
            projected_daily = float(np.mean(preds))
            forecast_value = float(np.sum(preds))
            forecast_value = max(forecast_value, 0.0)
            advanced_meta["pmdarima_order"] = getattr(fitted, "order", None)

    if model == "prophet" and method_used != "prophet" and Prophet is not None and len(recent_series) >= 30:
        dates = list(recent_df["date"])
        preds, fitted = _fit_prophet_forecast(dates, list(recent_series.tolist()), horizon_days)
        if preds is not None:
            method_used = "prophet"
            projected_daily = float(np.mean(preds))
            forecast_value = float(np.sum(preds))
            forecast_value = max(forecast_value, 0.0)
            advanced_meta["prophet_fitted"] = True

    # Confidence increases with history length and modestly with a stable trend estimate.
    base_conf = 0.35 + min(0.5, len(daily_demand) / 120)
    slope_boost = min(0.15, abs(slope) / max(1.0, avg_daily)) if avg_daily > 0 else 0.0
    confidence = min(0.98, base_conf + slope_boost + (0.12 if method_used != "regression" else 0.0))

    # Trend label for higher-level decision logic
    rel_change = 0.0
    try:
        rel_change = (projected_daily - avg_daily) / max(1.0, avg_daily) if avg_daily > 0 else 0.0
    except Exception:
        rel_change = 0.0

    if rel_change > 0.02:
        demand_trend = "UP"
    elif rel_change < -0.02:
        demand_trend = "DOWN"
    else:
        demand_trend = "FLAT"

    add_forecast_data(
        product_id=product_id,
        forecast_type="demand",
        forecast_value=forecast_value,
        horizon_days=horizon_days,
        metadata={
            "avg_daily_demand": round(avg_daily, 4),
            "history_days": int(len(daily_demand)),
            "regression_slope": round(float(slope), 6),
            "regression_intercept": round(float(intercept), 4),
            "demand_trend": demand_trend,
            "method": method_used,
            **advanced_meta,
        },
    )

    insight = (
        f"Projected demand over next {horizon_days} days is {forecast_value:.2f} units"
        f" (approx. {projected_daily:.2f} units/day). Recent average daily usage: {avg_daily:.2f}. Model: {method_used}."
    )
    store_memory(
        memory_type="forecast",
        product_id=product_id,
        content=insight,
        tags=["forecast", "demand", product_id],
    )

    return {
        "product_id": product_id,
        "forecast_type": "demand",
        "forecast_value": round(forecast_value, 2),
        "horizon_days": int(horizon_days),
        "avg_daily_demand": round(avg_daily, 2),
        "confidence": round(float(confidence), 2),
        "trend": demand_trend,
        "insight": insight,
    }


def predict_price_trend(product_id: str, horizon_days: int = 14) -> dict[str, Any]:
    history = get_price_history(product_id=product_id, days=max(30, horizon_days * 3))
    if len(history) < 2:
        return {
            "product_id": product_id,
            "forecast_type": "price",
            "forecast_value": 0.0,
            "horizon_days": int(horizon_days),
            "trend": "FLAT",
            "daily_slope": 0.0,
            "confidence": 0.25,
            "insight": "Insufficient market price history for price forecast.",
        }

    values = [float(point["market_price"]) for point in history]
    slope, intercept = _linear_regression(values)
    current_price = values[-1]
    projected_price = max(current_price + (slope * max(int(horizon_days), 1)), 0.01)

    # Express slope relative to current price to determine trend in percent/day
    pct_slope_per_day = (slope / max(1e-6, current_price))
    if pct_slope_per_day > 0.005:
        trend = "UP"
    elif pct_slope_per_day < -0.005:
        trend = "DOWN"
    else:
        trend = "FLAT"

    # Confidence scales with available history and magnitude of trend
    confidence = min(0.92, 0.4 + min(0.4, len(history) / 150) + min(0.12, abs(pct_slope_per_day) * 10))

    add_forecast_data(
        product_id=product_id,
        forecast_type="price",
        forecast_value=projected_price,
        horizon_days=horizon_days,
        metadata={
            "daily_slope": round(float(slope), 6),
            "regression_intercept": round(float(intercept), 4),
            "current_price": round(float(current_price), 2),
            "history_points": len(history),
            "trend": trend,
        },
    )

    change_percent = ((projected_price - current_price) / max(1e-6, current_price)) * 100

    insight = (
        f"Price forecast over {horizon_days} days indicates {trend} trend."
        f" Projected price: {projected_price:.2f} from current {current_price:.2f} ({change_percent:.2f}%)."
    )
    store_memory(
        memory_type="forecast",
        product_id=product_id,
        content=insight,
        tags=["forecast", "price", trend.lower(), product_id],
    )

    return {
        "product_id": product_id,
        "forecast_type": "price",
        "forecast_value": round(projected_price, 2),
        "horizon_days": int(horizon_days),
        "trend": trend,
        "daily_slope": round(float(slope), 4),
        "confidence": round(float(confidence), 2),
        "change_percent": round(float(change_percent), 2),
        "insight": insight,
    }
