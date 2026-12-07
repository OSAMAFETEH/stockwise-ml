# StockWise ML: Demand Forecasting and Inventory Risk Prioritization

Weekly demand forecasting (Linear Regression on log-transformed features) for the
top 30 products of the UCI Online Retail dataset, combined with inventory rules
that tell a shop owner which products are about to run out or are overstocked.

## Structure
- `data/raw/`        original `Online_Retail.xlsx` (copy it here, not in git)
- `data/processed/`  `weekly_demand.csv` (cleaned weekly demand per product)
- `src/`             `data_prep.py` (cleaning), `model.py` (features, training, metrics), `inventory.py` (risk logic)
- `models/`          `demand_model.joblib`, `metrics.csv`
- `backend/`         Flask REST API (loads the model, applies the inventory rules) and serves the frontend
- `frontend/`        web UI (HTML, CSS, JavaScript) that calls the backend through `/api`
- `app/`             optional Streamlit demo (alternative UI)
- `notebooks/`       exploration notebook (EDA, baselines)
- `report/`          report and slides
- `train.py`         runs the whole pipeline and saves the model

## Setup
```
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

## Run
```
python train.py               # rebuilds data/processed and models/
```
If `data/raw/Online_Retail.xlsx` is somewhere else:
`python train.py path/to/Online_Retail.xlsx`

## Run the application (backend + frontend)
```
python backend/app.py
```
Open http://127.0.0.1:5000 in the browser. The frontend (`frontend/`) is static files and talks to the
backend only through these endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | check that the server is running |
| GET | `/api/items` | list of products with names and average weekly sales |
| POST | `/api/decision` | one product: forecast, days of cover, risk level, suggested order, message, chart data |
| POST | `/api/overview` | all products sorted by urgency, with counts per risk level |

Example request body: `{"item": "22197", "current_stock": 800, "lead_time_days": 7, "overstock_days": 60, "service_level": "90%"}`

Optional Streamlit demo: `streamlit run app/streamlit_app.py`

## Results (last 8 weeks as test set)
| Model | MAE | WAPE % | Forecast Accuracy % | R2 |
|---|---|---|---|---|
| Baseline: last week | 453.63 | 65.54 | 34.46 | 0.019 |
| Baseline: mean of 4 weeks | 363.24 | 52.48 | 47.52 | 0.366 |
| Linear Regression (log) | 352.55 | 50.94 | 49.06 | 0.260 |

## Limitations
- Only one year of data, so yearly seasonality (for example November) cannot be learned.
- Demand is intermittent with wholesale spikes, which limits daily accuracy; weekly forecasting is used instead.
