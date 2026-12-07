import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

FEATURES = ["lag_1", "lag_2", "lag_3", "lag_4",
            "roll_mean_4", "roll_mean_8", "roll_std_4"]


def build_features(weekly):
    w = weekly[["item", "date", "sales"]].copy().sort_values(["item", "date"])
    w = w.reset_index(drop=True)
    g = w.groupby("item")["sales"]
    for k in [1, 2, 3, 4]:
        w[f"lag_{k}"] = g.shift(k)
    w["roll_mean_4"] = g.transform(lambda s: s.shift(1).rolling(4).mean())
    w["roll_mean_8"] = g.transform(lambda s: s.shift(1).rolling(8).mean())
    w["roll_std_4"] = g.transform(lambda s: s.shift(1).rolling(4).std())
    return w.dropna(subset=FEATURES)


def make_features(history):
    """Features for the next week from a list of past weekly sales (oldest first)."""
    h = list(history)
    return {"lag_1": h[-1], "lag_2": h[-2], "lag_3": h[-3], "lag_4": h[-4],
            "roll_mean_4": np.mean(h[-4:]), "roll_mean_8": np.mean(h[-8:]),
            "roll_std_4": np.std(h[-4:], ddof=1)}


def fit_log_linear(X, y):
    """Linear Regression on log1p of features and target."""
    return LinearRegression().fit(np.log1p(X[FEATURES]), np.log1p(y))


def predict_log_linear(model, X):
    return np.expm1(model.predict(np.log1p(X[FEATURES]))).clip(min=0)


def forecast_next_week(model, history):
    x = pd.DataFrame([make_features(history)])[FEATURES]
    return float(predict_log_linear(model, x)[0])


def wape(y, p):
    return np.abs(y - p).sum() / np.abs(y).sum()


def evaluate(y, p, name):
    w = wape(y, p)
    return {"model": name,
            "MAE": mean_absolute_error(y, p),
            "RMSE": float(np.sqrt(mean_squared_error(y, p))),
            "WAPE %": w * 100,
            "Forecast Accuracy %": (1 - w) * 100,
            "R2": r2_score(y, p)}
