from __future__ import annotations
import streamlit as st
import pandas as pd
from steel_sop.engine import normalize_input, monthly_history, forecast_baselines, grouped_demand, backlog_report, supply_snapshot
from steel_sop.report import build_sop_workbook

st.set_page_config(page_title="SteelSOP | S&OP Platform", page_icon="🏭", layout="wide")
st.title("🏭 SteelSOP — Sales & Operations Planning")
st.caption("Demand, backlog and supply visibility for steel service centres")

with st.sidebar:
    st.header("Planning configuration")
    horizon = st.selectbox("Forecast horizon (months)", [1, 2, 3, 4, 6, 12], index=2)
    window = st.selectbox("Weighted average window", [2, 3, 4, 6], index=1)
    st.info("Forecast and open backlog remain separate to avoid accidental double counting.")

uploaded = st.file_uploader("Upload steel order Excel file", type=["xlsx", "xls"])
if not uploaded:
    st.markdown("""
    ### Start with your Book2-style order export
    Required fields: **SO CREATE** and **Order Qty.**

    Recommended fields: customer, division, raw material grade, thickness, width,
    open quantity, FG stock, total WIP, customer required date and committed date.
    """)
    st.stop()

try:
    raw = pd.read_excel(uploaded)
    data, mapping = normalize_input(raw)
except Exception as exc:
    st.error(f"Unable to read or map the uploaded workbook: {exc}")
    st.stop()

st.success(f"Loaded {len(data):,} order lines and {len(raw.columns):,} source columns.")
with st.expander("Detected input column mapping"):
    st.dataframe(pd.DataFrame([{"Field": k, "Source column": v or "Not found"} for k, v in mapping.items()]), use_container_width=True)

history = monthly_history(data)
if history.empty:
    st.warning("No usable order dates found.")
    st.stop()
forecast = forecast_baselines(history, horizon=horizon, window=window)
backlog = backlog_report(data)
supply = supply_snapshot(data)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Order lines", f"{len(data):,}")
c2.metric("Historical order qty", f"{data['__order_qty'].sum():,.0f} MT")
c3.metric("Open backlog", f"{data['__open_qty'].sum():,.0f} MT" if "__open_qty" in data else "N/A")
c4.metric("Customers", f"{data['__customer'].nunique():,}" if "__customer" in data else "N/A")

t1, t2, t3, t4, t5 = st.tabs(["Demand", "Customers & Materials", "Backlog", "Supply", "Export"])
with t1:
    st.subheader("Monthly order intake")
    st.bar_chart(history.set_index("Month")["Order Qty (MT)"])
    st.subheader("Demand forecast scenarios")
    st.dataframe(forecast, use_container_width=True)
    st.caption("Simple statistical baselines only; they are not validated predictions.")
with t2:
    left, right = st.columns(2)
    with left:
        st.markdown("#### Customer demand")
        cust = grouped_demand(data, ["customer"], len(history))
        st.dataframe(cust.head(30), use_container_width=True)
    with right:
        st.markdown("#### Division demand")
        div = grouped_demand(data, ["division"], len(history))
        st.dataframe(div, use_container_width=True)
    st.markdown("#### Material demand — division / raw grade / thickness / width")
    mat = grouped_demand(data, ["division", "raw_grade", "thickness", "width"], len(history))
    st.dataframe(mat.head(100), use_container_width=True)
with t3:
    st.subheader("Open order backlog")
    st.write(f"{len(backlog):,} rows with positive open quantity." if "__open_qty" in data else "Open Qty field not found.")
    display_cols = [c for c in ["__customer","__division","__raw_grade","__grade","__thickness","__width","__open_qty","__req_date","__commit_date"] if c in backlog]
    st.dataframe(backlog[display_cols] if display_cols else backlog.head(200), use_container_width=True)
with t4:
    st.subheader("Source-reported supply measures")
    st.dataframe(supply, use_container_width=True)
    st.warning("FG stock, total WIP, process WIP and handover measures may overlap. This version does not calculate a net production requirement from unallocated totals.")
with t5:
    workbook = build_sop_workbook(data, horizon=horizon, window=window)
    st.download_button("Download S&OP Excel workbook", data=workbook,
                       file_name="SteelSOP_Output.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.success("Workbook includes dashboard, monthly history, forecast, customer/division/material analysis, backlog, supply snapshot, methodology and source data.")
