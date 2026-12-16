from __future__ import annotations
from io import BytesIO
import pandas as pd
from .engine import monthly_history, forecast_baselines, grouped_demand, backlog_report, supply_snapshot

def build_sop_workbook(data: pd.DataFrame, horizon: int = 3, window: int = 3) -> bytes:
    history = monthly_history(data)
    forecast = forecast_baselines(history, horizon=horizon, window=window)
    # Estimate the number of complete months from the history actually retained.
    n_months = max(len(history), 1)
    division = grouped_demand(data, ["division"], n_months)
    customer = grouped_demand(data, ["customer"], n_months)
    material = grouped_demand(data, ["division", "raw_grade", "thickness", "width"], n_months)
    backlog = backlog_report(data)
    supply = supply_snapshot(data)
    notes = pd.DataFrame([
        ["Forecast basis", "Order Qty. grouped by order creation month."],
        ["Partial month", "Latest month is excluded when its last order date is before day 25."],
        ["Backlog", "Open Qty is reported separately; it is not automatically added to forecast."],
        ["Supply", "FG stock, total WIP and dispatch are shown separately; overlapping fields are not netted."],
        ["Limitations", "Baseline only. Validate with longer order and dispatch history before operational use."],
    ], columns=["Topic", "Explanation"])
    out = BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl", datetime_format="dd-mmm-yyyy") as writer:
        history.to_excel(writer, sheet_name="Monthly_History", index=False)
        forecast.to_excel(writer, sheet_name="Demand_Forecast", index=False)
        division.to_excel(writer, sheet_name="Division_Summary", index=False)
        customer.to_excel(writer, sheet_name="Customer_Forecast", index=False)
        material.to_excel(writer, sheet_name="Material_Forecast", index=False)
        backlog.to_excel(writer, sheet_name="Open_Backlog", index=False)
        supply.to_excel(writer, sheet_name="Supply_Snapshot", index=False)
        notes.to_excel(writer, sheet_name="Methodology_Notes", index=False)
        data.drop(columns=[c for c in data.columns if c.startswith("__")], errors="ignore").to_excel(writer, sheet_name="Source_Data", index=False)
        dashboard = pd.DataFrame([
            ["Order lines", len(data)],
            ["Customers", data["__customer"].nunique() if "__customer" in data else None],
            ["Historical order quantity (MT)", float(data["__order_qty"].sum())],
            ["Open backlog (MT)", float(data["__open_qty"].sum()) if "__open_qty" in data else None],
            ["Forecast method", "Simple average and weighted moving average"],
        ], columns=["KPI", "Value"])
        dashboard.to_excel(writer, sheet_name="SOP_Dashboard", index=False)
    return out.getvalue()
