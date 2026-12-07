"""StockWise ML - backend (Flask REST API) that also serves the frontend files.

Run from the project root:   python backend/app.py
Then open:                   http://127.0.0.1:5000
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory

from src.inventory import inventory_decision, overview_table, history_with_forecast

FRONTEND = ROOT / "frontend"
SERVICE_Z = {"80%": 0.84, "90%": 1.28, "95%": 1.645, "99%": 2.33}

app = Flask(__name__, static_folder=None)

# ---- load the trained model and data once, when the server starts ----
weekly = pd.read_csv(ROOT / "data" / "processed" / "weekly_demand.csv",
                     parse_dates=["date"], dtype={"item": str})
model = joblib.load(ROOT / "models" / "demand_model.joblib")["model"]
_names_path = ROOT / "data" / "processed" / "item_names.csv"
NAMES = (pd.read_csv(_names_path, dtype=str, index_col=0)["name"].to_dict()
         if _names_path.exists() else {})
ITEMS = sorted(weekly["item"].unique())


def pretty(code):
    return " ".join(str(NAMES.get(code, "")).split()).title() or f"Product {code}"


def avg_last_4(code):
    s = weekly[weekly["item"] == code].sort_values("date")["sales"]
    return int(s.tail(4).mean())


def read_settings(body):
    """Validate the settings sent by the frontend."""
    try:
        lead = int(body.get("lead_time_days", 7))
        over = int(body.get("overstock_days", 60))
    except (TypeError, ValueError):
        raise ValueError("lead_time_days and overstock_days must be whole numbers")
    service = str(body.get("service_level", "90%"))
    if not 1 <= lead <= 60:
        raise ValueError("lead_time_days must be between 1 and 60")
    if not 14 <= over <= 365:
        raise ValueError("overstock_days must be between 14 and 365")
    if service not in SERVICE_Z:
        raise ValueError("service_level must be one of " + ", ".join(SERVICE_Z))
    return lead, over, SERVICE_Z[service]


def read_stock(value):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError("stock must be a whole number")
    if n < 0:
        raise ValueError("stock cannot be negative")
    return n


def clean_decision(d):
    """Plain Python types, so the result can be sent as JSON."""
    return {"item": d["item"], "name": pretty(d["item"]),
            "current_stock": int(d["current_stock"]),
            "forecast_week": int(d["forecast_week"]),
            "days_of_cover": float(d["days_of_cover"]),
            "risk": d["risk"], "reorder_qty": int(d["reorder_qty"]),
            "message": d["message"]}


# ------------------------------ API ------------------------------
@app.after_request
def add_cors(resp):
    # lets the frontend be opened from another origin during development
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


@app.errorhandler(ValueError)
def bad_request(e):
    return jsonify({"error": str(e)}), 400


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "products": len(ITEMS)})


@app.get("/api/items")
def items():
    return jsonify([{"item": i, "name": pretty(i), "avg_last_4_weeks": avg_last_4(i)}
                    for i in ITEMS])


@app.post("/api/decision")
def decision():
    """One product: forecast, days of cover, risk level, reorder quantity, chart data."""
    body = request.get_json(silent=True) or {}
    item = str(body.get("item", ""))
    if item not in ITEMS:
        raise ValueError(f"unknown product: {item!r}")
    stock = read_stock(body.get("current_stock"))
    lead, over, z = read_settings(body)

    d = inventory_decision(weekly, model, item, stock, lead_time_days=lead,
                           overstock_days=over, service_z=z)
    h = history_with_forecast(weekly, model, item)
    chart = {"dates": [str(pd.Timestamp(t).date()) for t in h.index],
             "actual": [None if pd.isna(v) else float(v) for v in h["Actual"]],
             "forecast": [None if pd.isna(v) else float(v) for v in h["Forecast"]]}
    return jsonify({"decision": clean_decision(d), "chart": chart})


@app.post("/api/overview")
def overview():
    """All products, sorted by urgency, plus counts per risk level."""
    body = request.get_json(silent=True) or {}
    lead, over, z = read_settings(body)
    given = body.get("stock") or {}
    stock = {i: read_stock(given.get(i, avg_last_4(i))) for i in ITEMS}
    t = overview_table(weekly, model, stock, lead_time_days=lead,
                       overstock_days=over, service_z=z)
    rows = [clean_decision(r) for r in t.to_dict("records")]
    counts = {k: 0 for k in ["Critical", "High", "Overstock", "Healthy"]}
    for r in rows:
        counts[r["risk"]] += 1
    return jsonify({"counts": counts, "rows": rows})


# --------------------------- frontend files ---------------------------
@app.get("/")
def index():
    return send_from_directory(FRONTEND, "index.html")


@app.get("/<path:path>")
def static_files(path):
    return send_from_directory(FRONTEND, path)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)),
            debug=False, use_reloader=False)
