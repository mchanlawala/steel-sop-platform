# SteelSOP — Steel Service Centre S&OP Platform

Excel-driven Sales & Operations Planning for steel service centres.

## Features
- Upload Book2-style Excel order exports.
- Monthly order-intake history and 3-month demand baselines.
- Simple average and weighted moving average forecasting.
- Customer, division and material-dimension analysis.
- Open backlog separated from forecast to reduce double counting.
- FG stock, WIP and production fields shown as separate source measures.
- Downloadable multi-sheet S&OP Excel workbook.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Expected input fields
The application recognises Book2 fields including `SO CREATE`, `B P Name`, `DIVISION`, `RAW MAT GRADE`, `GRADE`, `THICKNESS`, `WIDTH`, `Order Qty.`, `Open Qty`, `FG STK`, `TOTAL-WIP`, `Customer Req date`, and `Committed Date`.

Column mapping is configurable in the UI for alternative exports.

## Forecasting assumptions
- Historical order intake is grouped by `SO CREATE`.
- The most recent incomplete month is excluded by default.
- Weighted moving average assigns greater weight to newer months.
- Open backlog remains separate from forecast demand; do not simply add both without time-phasing and forecast-consumption logic.
- Supply measures are shown separately because FG stock, total WIP, process WIP and handover fields may overlap.

This is an initial planning baseline, not a validated statistical forecast or finite-capacity production schedule. Use 24–36 months of order and dispatch history for stronger validation and seasonality analysis.

## Privacy
Do not commit actual customer/order exports to this public repository. Use synthetic or anonymised data only.
