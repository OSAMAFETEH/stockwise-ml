"""Load and clean the Online Retail data, then build daily and weekly demand."""
import pandas as pd


def load_raw(path):
    if str(path).lower().endswith(".csv"):
        return pd.read_csv(path, parse_dates=["InvoiceDate"])
    return pd.read_excel(path)


def clean(raw):
    """Remove cancelled orders (and the original orders they cancelled),
    bad rows, and non-product codes."""
    df = raw.copy()
    df["StockCode"] = df["StockCode"].astype(str)
    is_cancel = df["InvoiceNo"].astype(str).str.startswith("C")

    cancels = df[is_cancel & df["CustomerID"].notna()].copy()
    cancels["Quantity"] = cancels["Quantity"].abs()
    orig = df[~is_cancel & df["CustomerID"].notna()].copy()
    orig["orig_idx"] = orig.index

    keys = ["StockCode", "CustomerID", "Quantity"]
    matched = pd.merge_asof(
        cancels.sort_values("InvoiceDate")[keys + ["InvoiceDate"]],
        orig.sort_values("InvoiceDate")[keys + ["InvoiceDate", "orig_idx"]],
        on="InvoiceDate", by=keys, direction="backward")
    to_drop = matched["orig_idx"].dropna().astype(int).unique()
    df = df.drop(index=to_drop)

    df = df[~df["InvoiceNo"].astype(str).str.startswith("C")]
    df = df[(df["Quantity"] > 0) & (df["UnitPrice"] > 0)]
    df = df[df["StockCode"].str.match(r"^\d{5}")]
    df["date"] = df["InvoiceDate"].dt.normalize()
    return df


def build_daily(df, top_n=30):
    top_items = df.groupby("StockCode")["Quantity"].sum().nlargest(top_n).index
    d = df[df["StockCode"].isin(top_items)]
    daily = (d.groupby(["StockCode", "date"])["Quantity"].sum()
              .reset_index()
              .rename(columns={"StockCode": "item", "Quantity": "sales"}))
    all_days = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    idx = pd.MultiIndex.from_product([top_items, all_days], names=["item", "date"])
    daily = (daily.set_index(["item", "date"]).reindex(idx, fill_value=0)
                  .reset_index())
    daily["item"] = daily["item"].astype(str)
    return daily.sort_values(["item", "date"]).reset_index(drop=True)


def build_weekly(daily):
    weekly = (daily.groupby(["item", pd.Grouper(key="date", freq="W")])["sales"]
                   .sum().reset_index().sort_values(["item", "date"]))
    weeks = sorted(weekly["date"].unique())
    # the first and last weeks are incomplete, so drop them
    weekly = weekly[(weekly["date"] > weeks[0]) & (weekly["date"] < weeks[-1])]
    return weekly.reset_index(drop=True)


def build_item_names(raw, items):
    """Most common description for each product code (used by the UI)."""
    r = raw[["StockCode", "Description"]].dropna().copy()
    r["StockCode"] = r["StockCode"].astype(str)
    names = r.groupby("StockCode")["Description"].agg(lambda x: x.value_counts().index[0])
    return names[names.index.isin([str(i) for i in items])]
