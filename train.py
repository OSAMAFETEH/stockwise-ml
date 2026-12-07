"""Run the full pipeline: clean -> weekly demand -> evaluate -> train -> save.

Usage:  python train.py [path_to_Online_Retail.xlsx_or_csv]
"""
import sys
import joblib
import numpy as np
import pandas as pd

from src.data_prep import load_raw, clean, build_daily, build_weekly, build_item_names
from src.model import (FEATURES, build_features, fit_log_linear,
                       predict_log_linear, evaluate)

RAW_PATH = sys.argv[1] if len(sys.argv) > 1 else "data/raw/Online_Retail.xlsx"
TEST_WEEKS = 8

print("Loading and cleaning...")
raw = load_raw(RAW_PATH)
df = clean(raw)
print(f"  rows: {len(raw)} -> {len(df)} | max single quantity: {df['Quantity'].max()}")

daily = build_daily(df, top_n=30)
weekly = build_weekly(daily)
weekly.to_csv("data/processed/weekly_demand.csv", index=False)
build_item_names(raw, weekly["item"].unique()).to_csv("data/processed/item_names.csv", header=["name"])
print(f"  weekly rows: {len(weekly)} | items: {weekly['item'].nunique()}")

# Baselines (same definitions as the notebook)
g = weekly.groupby("item")["sales"]
weekly["pred_naive_1"] = g.shift(1)
weekly["pred_mean_4"] = g.transform(lambda s: s.shift(1).rolling(4).mean())

w = build_features(weekly)
cutoff = weekly["date"].max() - pd.Timedelta(weeks=TEST_WEEKS)
train, test = w[w["date"] <= cutoff], w[w["date"] > cutoff]
print(f"  train until {cutoff.date()} | train {len(train)} | test {len(test)}")

model_eval = fit_log_linear(train, train["sales"])
test = test.copy()
test["pred_lr_log"] = predict_log_linear(model_eval, test)

wt = weekly[weekly["date"] > cutoff]
test = test.merge(wt[["item", "date", "pred_naive_1", "pred_mean_4"]],
                  on=["item", "date"], how="left")

metrics = pd.DataFrame([
    evaluate(test["sales"], test["pred_naive_1"], "Baseline 1: Last week"),
    evaluate(test["sales"], test["pred_mean_4"], "Baseline 2: Mean of 4 weeks"),
    evaluate(test["sales"], test["pred_lr_log"], "Linear Regression (log)"),
]).round(3)
print("\nTest metrics:")
print(metrics.to_string(index=False))
metrics.to_csv("models/metrics.csv", index=False)

# Final model on all data
final_model = fit_log_linear(w, w["sales"])
joblib.dump({"model": final_model, "features": FEATURES}, "models/demand_model.joblib")
print("\nSaved: models/demand_model.joblib, models/metrics.csv, data/processed/weekly_demand.csv")
