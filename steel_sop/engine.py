from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
import numpy as np
import pandas as pd


ALIASES = {
    "date": ["SO CREATE", "SO_CREATE", "Order Date", "Order Creation Date"],
    "customer": ["B P Name", "BP Name", "Customer", "Customer Name"],
    "division": ["DIVISION", "Division"],
    "raw_grade": ["RAW MAT GRADE", "Raw Material Grade", "Raw Grade"],
    "grade": ["GRADE", "Finished Grade"],
    "thickness": ["THICKNESS", "Thickness"],
    "width": ["WIDTH", "Width"],
    "order_qty": ["Order Qty.", "Order Qty", "Order Quantity", "Order_Qty"],
    "open_qty": ["Open Qty", "Open Quantity", "Open_Qty"],
    "fg_stock": ["FG STK", "FG Stock", "FG_Stock"],
    "wip": ["TOTAL-WIP", "Total WIP", "TOTAL WIP"],
    "dispatch": ["DISPATCH", "Dispatch"],
    "req_date": ["Customer Req date", "Customer Required Date"],
    "commit_date": ["Committed Date", "Commit Date"],
}

def find_column(columns: Iterable[str], key: str, override: str | None = None) -> str | None:
    cols = list(columns)
    if override and override in cols:
        return override
    for alias in ALIASES.get(key, []):
        if alias in cols:
            return alias
    return None

def normalize_input(frame: pd.DataFrame, mapping: dict[str, str] | None = None) -> tuple[pd.DataFrame, dict[str, str | None]]:
    data = frame.copy()
    mapping = mapping or {}
    resolved = {key: find_column(data.columns, key, mapping.get(key)) for key in ALIASES}
    required = ["date", "order_qty"]
    missing = [key for key in required if not resolved[key]]
    if missing:
        raise ValueError("Missing required input columns: " + ", ".join(missing))
    for key, col in resolved.items():
        if col:
            data[f"__{key}"] = data[col]
    data["__date"] = pd.to_datetime(data["__date"], errors="coerce")
    for key in ["order_qty", "open_qty", "fg_stock", "wip", "dispatch"]:
        col = f"__{key}"
        if col in data:
            data[col] = pd.to_numeric(data[col], errors="coerce").fillna(0.0)
    return data, resolved

def monthly_history(data: pd.DataFrame, include_partial_latest: bool = False) -> pd.DataFrame:
    d = data.dropna(subset=["__date"]).copy()
    if d.empty:
        return pd.DataFrame(columns=["Month", "Order Lines", "Order Qty (MT)", "Open Qty (MT)"])
    d["Month"] = d["__date"].dt.to_period("M").dt.to_timestamp()
    result = d.groupby("Month").agg(
        **{"Order Lines": ("__date", "size"), "Order Qty (MT)": ("__order_qty", "sum")}
    ).reset_index()
    if "__open_qty" in d:
        op = d.groupby("Month")["__open_qty"].sum().rename("Open Qty (MT)")
        result = result.merge(op, on="Month", how="left")
    else:
        result["Open Qty (MT)"] = 0.0
    if not include_partial_latest and len(result) > 1:
        latest = result["Month"].max()
        latest_dates = d.loc[d["Month"] == latest, "__date"]
        # Conservative rule: if the latest observed order date is before day 25, treat it as partial.
        if latest_dates.max().day < 25:
            result = result[result["Month"] < latest]
    return result.sort_values("Month").reset_index(drop=True)

def forecast_baselines(history: pd.DataFrame, horizon: int = 3, window: int = 3,
                       weights: list[float] | None = None) -> pd.DataFrame:
    if horizon < 1 or window < 1:
        raise ValueError("horizon and window must be positive")
    if history.empty:
        raise ValueError("No monthly history available for forecasting")
    values = history["Order Qty (MT)"].tail(window).astype(float).to_numpy()
    if len(values) == 0:
        raise ValueError("No historical order quantities available")
    avg = float(history["Order Qty (MT)"].mean())
    if weights is None:
        weights_arr = np.arange(1, len(values) + 1, dtype=float)
    else:
        weights_arr = np.asarray(weights[:len(values)], dtype=float)
        if len(weights_arr) != len(values):
            weights_arr = np.arange(1, len(values) + 1, dtype=float)
    if np.any(weights_arr < 0) or weights_arr.sum() == 0:
        raise ValueError("Weights must be non-negative and have a positive sum")
    wma = float(np.average(values, weights=weights_arr))
    start = history["Month"].max() + pd.offsets.MonthBegin(1)
    months = pd.date_range(start, periods=horizon, freq="MS")
    return pd.DataFrame({
        "Forecast Month": months,
        "Simple Average (MT)": [avg] * horizon,
        "Weighted Moving Average (MT)": [wma] * horizon,
    })

def grouped_demand(data: pd.DataFrame, dimensions: list[str], history_months: int) -> pd.DataFrame:
    cols = [f"__{d}" for d in dimensions if f"__{d}" in data.columns]
    if not cols:
        return pd.DataFrame({"Historical Order Qty (MT)": [data["__order_qty"].sum()]})
    d = data.dropna(subset=["__date"]).copy()
    d["__month"] = d["__date"].dt.to_period("M").dt.to_timestamp()
    latest = d["__month"].max()
    # Exclude a partial latest month using same conservative threshold as monthly history.
    max_day = d.loc[d["__month"] == latest, "__date"].max().day
    if max_day < 25:
        d = d[d["__month"] < latest]
    summary = d.groupby(cols, dropna=False).agg(
        **{"Order Lines": ("__order_qty", "size"),
           "Historical Order Qty (MT)": ("__order_qty", "sum")}
    ).reset_index()
    summary["Average Monthly Demand (MT)"] = summary["Historical Order Qty (MT)"] / max(history_months, 1)
    summary["3-Month Baseline (MT)"] = summary["Average Monthly Demand (MT)"] * 3
    return summary.sort_values("Historical Order Qty (MT)", ascending=False)

def backlog_report(data: pd.DataFrame) -> pd.DataFrame:
    if "__open_qty" not in data:
        return pd.DataFrame({"Note": ["Open Qty column not found in uploaded data"]})
    return data.loc[data["__open_qty"] > 0].copy()

def supply_snapshot(data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for key, label, note in [
        ("__fg_stock", "FG stock", "Reported FG stock; availability/date/grade matching not validated."),
        ("__wip", "Total WIP", "Use this total instead of adding process-level WIP columns again."),
        ("__dispatch", "Dispatch", "Source-reported dispatch; confirm period and meaning."),
    ]:
        if key in data:
            rows.append({"Measure": label, "Total": float(data[key].sum()), "Planning note": note})
    return pd.DataFrame(rows)
