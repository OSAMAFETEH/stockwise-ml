import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib
import pandas as pd
import streamlit as st

from src.inventory import inventory_decision, history_with_forecast, overview_table

st.set_page_config(page_title="StockWise ML", page_icon="📦", layout="wide")


@st.cache_resource
def load_model():
    return joblib.load(ROOT / "models" / "demand_model.joblib")["model"]


@st.cache_data
def load_weekly():
    return pd.read_csv(ROOT / "data" / "processed" / "weekly_demand.csv",
                       parse_dates=["date"], dtype={"item": str})


model = load_model()
weekly = load_weekly()
items = sorted(weekly["item"].unique())

st.title("📦 StockWise ML")
st.caption("Demand forecasting and inventory risk prioritization")

with st.sidebar:
    st.header("Settings")
    lead_time = st.number_input("Supply lead time (days)", 1, 60, 7)
    overstock_days = st.number_input("Overstock threshold (days of cover)", 14, 365, 60)

RISK_ICON = {"Critical": "🔴", "High": "🟠", "Overstock": "🔵", "Healthy": "🟢"}

tab1, tab2 = st.tabs(["Check one product", "Inventory overview"])

with tab1:
    c1, c2 = st.columns(2)
    item = c1.selectbox("Product code", items)
    last4 = int(weekly[weekly["item"] == item].sort_values("date")["sales"].tail(4).mean())
    stock = c2.number_input("Current stock (units)", min_value=0, value=last4, step=50)

    r = inventory_decision(weekly, model, item, stock,
                           lead_time_days=lead_time, overstock_days=overstock_days)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Forecast next week", f"{r['forecast_week']:,} units")
    m2.metric("Days of cover", r["days_of_cover"])
    m3.metric("Risk level", f"{RISK_ICON[r['risk']]} {r['risk']}")
    m4.metric("Suggested order", f"{r['reorder_qty']:,} units")

    box = {"Critical": st.error, "High": st.warning,
           "Overstock": st.info, "Healthy": st.success}[r["risk"]]
    box(r["message"])

    st.subheader("Weekly demand and next week's forecast")
    st.line_chart(history_with_forecast(weekly, model, item))

with tab2:
    st.write("Edit the current stock for each product (demo values shown). Products are sorted by urgency.")
    
    mult = [0.3, 0.8, 1.5, 3, 10]
    default = pd.DataFrame({
        "item": items,
        "current_stock": [int(weekly[weekly["item"] == i].sort_values("date")["sales"]
                              .tail(4).mean() * mult[n % len(mult)])
                          for n, i in enumerate(items)]})
    edited = st.data_editor(default, hide_index=True, disabled=["item"],
                            use_container_width=True, key="stock_editor")

    table = overview_table(weekly, model,
                           dict(zip(edited["item"], edited["current_stock"])),
                           lead_time_days=lead_time, overstock_days=overstock_days)

    k = table["risk"].value_counts()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("🔴 Critical", int(k.get("Critical", 0)))
    k2.metric("🟠 High", int(k.get("High", 0)))
    k3.metric("🔵 Overstock", int(k.get("Overstock", 0)))
    k4.metric("🟢 Healthy", int(k.get("Healthy", 0)))

    show = table[["item", "current_stock", "forecast_week", "days_of_cover",
                  "risk", "reorder_qty"]].copy()
    show["risk"] = show["risk"].map(lambda x: f"{RISK_ICON[x]} {x}")
    st.dataframe(show, hide_index=True, use_container_width=True)
