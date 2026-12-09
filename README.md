# Travel Expense Manager

Track travel expenses, auto-categorize spending, and predict whether you will stay within budget.
Built with **Python, Streamlit and SQLite**.

## Features

| Objective | How it works |
|---|---|
| Track travel expenses | Trips and expenses stored in SQLite, with add / edit / delete, filters, search and CSV export |
| Categorize spending | Keyword-based auto-categorizer (Transport, Accommodation, Food & Drinks, Sightseeing, Shopping, Health, Communication, Other) or pick manually |
| Predict budget | (1) Forecasts the final cost of a trip in progress with a run-rate model and a linear-regression trend model. (2) Suggests a budget for a new trip from your past trips, per category, with a safety buffer |

## Guided flow

`Home → 1 Create Trip → 2 Add Expense → 3 Expenses → 4 Dashboard → 5 Budget Prediction`

Each page shows a step tracker and has **Back / Next** buttons. Extra buttons: quick-pick expense chips,
**Quick add** pop-up on the dashboard, chart filters and style switch, sort options, delete confirmation,
and one-click "use suggested budget".

## Run

```bash
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Click **Load sample data** in the sidebar to see the dashboard and predictions straight away.
The database file `travel_expenses.db` is created automatically (change it with the `TRAVEL_DB` env var).

Tests: `python -m pytest`

## Project layout

```
app.py            Streamlit pages + navigation (Home + 5 guided steps)
ui.py             Theme, CSS and HTML components (hero, step tracker, brand)
.streamlit/       Theme config
assets/           travel_banner.jpg shown on the Home page
db.py             SQLite schema + CRUD, foreign keys with cascade delete
categorizer.py    Rule-based category suggestion
predictor.py      Forecast + new-trip budget suggestion
sample_data.py    Demo data
tests/            Offline tests (db, categorizer, predictor)
```

## How the prediction works

**Forecast for the active trip**
- *Run-rate model:* `daily rate = 0.6 × average of last 3 days + 0.4 × overall daily average`, then `projected = spent + rate × days left`.
- *Trend model:* linear regression (`numpy.polyfit`) on cumulative spend, extended to the last trip day. Needs 3+ days of data.
- Headline projection = mean of the two. Status: **on track** (below 90% of budget), **at risk** (90–105%), **over budget** (above 105%).
- Also shows a *safe daily spend* = remaining budget ÷ days left.

**Budget for a new trip**
- For each past trip, compute spend per day per category, average across trips, scale to the new trip length, add the buffer.

## Interview talking points

1. **Separation of concerns.** UI (`app.py`) holds no business logic; `db`, `categorizer` and `predictor` are plain functions that are unit tested without Streamlit.
2. **Data integrity.** SQLite `CHECK` constraints (amount > 0, end ≥ start), foreign keys and cascade delete, plus validation in Python.
3. **Why rule-based categorization.** Short text like "uber to airport", deterministic, offline, instant, easy to extend. Whole-word matching avoids false hits ("bar" in "Barcelona").
4. **Why two forecast models.** Recent spending predicts better than day-1 habits, while regression captures steady growth. Averaging is more stable on small samples.
5. **Edge cases handled.** Advance bookings before the trip, finished trips, trips with no data, fewer than 3 days of data.
6. **Streamlit rerun model.** Short-lived SQLite connections per call avoid sharing connections across threads.

## Ideas to extend

Multi-currency with exchange rates, receipt photo upload, splitting expenses between travelers, monthly email summary,
a learned categorizer (TF-IDF + logistic regression) trained on your own corrections, and user login.
