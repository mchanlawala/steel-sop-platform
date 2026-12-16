import pandas as pd
from steel_sop.engine import normalize_input, monthly_history, forecast_baselines, grouped_demand

def sample():
    return pd.DataFrame({
        "SO CREATE": pd.to_datetime(["2025-01-05","2025-01-15","2025-02-05","2025-02-15","2025-03-05","2025-03-15"]),
        "Order Qty.": [10, 20, 30, 40, 50, 60],
        "Open Qty": [5, 5, 10, 10, 20, 20],
        "B P Name": ["A","B","A","B","A","B"],
        "DIVISION": ["CRCA"]*6,
        "RAW MAT GRADE": ["G1"]*6,
        "THICKNESS": [1.0]*6,
        "WIDTH": [1000]*6,
    })

def test_normalize_and_history():
    data, mapping = normalize_input(sample())
    hist = monthly_history(data, include_partial_latest=True)
    assert len(hist) == 3
    assert hist["Order Qty (MT)"].tolist() == [30, 70, 110]

def test_forecast_baselines():
    data, _ = normalize_input(sample())
    hist = monthly_history(data, include_partial_latest=True)
    out = forecast_baselines(hist, horizon=2, window=2)
    assert len(out) == 2
    assert out["Simple Average (MT)"].iloc[0] == 70
    assert out["Weighted Moving Average (MT)"].iloc[0] > 70

def test_grouped_demand():
    data, _ = normalize_input(sample())
    result = grouped_demand(data, ["customer"], history_months=3)
    assert set(result["__customer"]) == {"A", "B"}
