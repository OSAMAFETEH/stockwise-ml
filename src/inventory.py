"""Inventory decision logic: Days of Cover, risk level, reorder quantity, message."""
import numpy as np
from src.model import forecast_next_week


def inventory_decision(weekly, model, item, current_stock, lead_time_days=7,
                       service_z=1.28, overstock_days=60):
    hist = weekly[weekly["item"] == str(item)].sort_values("date")["sales"].values
    f_week = forecast_next_week(model, hist)
    f_day = max(f_week / 7, 0.01)

    cover = current_stock / f_day
    lead_demand = f_day * lead_time_days
    safety = service_z * np.std(hist[-8:], ddof=1) * np.sqrt(lead_time_days / 7)
    safety_days = safety / f_day
    reorder_qty = max(0, lead_demand + safety - current_stock)

    if cover < lead_time_days:
        risk = "Critical"
        msg = (f"Stock covers only {cover:.1f} days but supply takes {lead_time_days} days. "
               f"You will run out before the order arrives. Order {reorder_qty:.0f} units now.")
    elif cover < lead_time_days + safety_days:
        risk = "High"
        msg = (f"Stock covers {cover:.1f} days, close to the supply time ({lead_time_days} days) "
               f"with no safety buffer. Order {reorder_qty:.0f} units soon.")
    elif cover > overstock_days:
        risk = "Overstock"
        msg = (f"Stock covers {cover:.0f} days of expected demand. "
               f"Do not reorder, and consider a promotion.")
    else:
        risk = "Healthy"
        msg = f"Stock covers {cover:.1f} days of expected demand. No action needed."

    return {"item": str(item), "current_stock": current_stock,
            "forecast_week": round(f_week), "days_of_cover": round(cover, 1),
            "risk": risk, "reorder_qty": round(reorder_qty), "message": msg}


RISK_ORDER = {"Critical": 0, "High": 1, "Overstock": 2, "Healthy": 3}


def history_with_forecast(weekly, model, item, weeks=20):
    """Table for a line chart: last N weeks of actual sales plus next week's forecast."""
    import pandas as pd
    h = weekly[weekly["item"] == str(item)].sort_values("date").tail(weeks)
    f = forecast_next_week(model, weekly[weekly["item"] == str(item)]
                           .sort_values("date")["sales"].values)
    out = pd.DataFrame({"Actual": h["sales"].values}, index=h["date"].values)
    out["Forecast"] = float("nan")
    last_date = h["date"].max()
    out.loc[last_date, "Forecast"] = h["sales"].values[-1]       # connect the lines
    out.loc[last_date + pd.Timedelta(weeks=1), "Forecast"] = f
    return out


def overview_table(weekly, model, stock_by_item, lead_time_days=7, overstock_days=60,
                   service_z=1.28):
    """Decision for every product, sorted from most to least urgent."""
    import pandas as pd
    rows = [inventory_decision(weekly, model, item, stock,
                               lead_time_days=lead_time_days,
                               overstock_days=overstock_days,
                               service_z=service_z)
            for item, stock in stock_by_item.items()]
    df = pd.DataFrame(rows)
    df["_order"] = df["risk"].map(RISK_ORDER)
    df = df.sort_values(["_order", "days_of_cover"]).drop(columns="_order")
    return df.reset_index(drop=True)
