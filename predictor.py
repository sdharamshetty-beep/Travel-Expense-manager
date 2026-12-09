"""Budget prediction.

Two complementary tools:

1. forecast_trip()  - "Will I stay within budget?"  Projects the final cost of a
   trip in progress using two models and reports a status.
     * Run-rate model: blends the overall daily average with a recent-days
       average (recent behaviour is usually a better predictor than day 1).
     * Trend model: linear regression (numpy.polyfit) on cumulative spend.
   The headline projection is the mean of the two, which is more stable than
   either alone on small samples.

2. suggest_budget() - "What budget should I set for my next trip?"  Learns the
   average spend per day per category from past trips and scales it to the new
   trip length, plus a safety buffer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

RECENT_DAYS = 3
RECENT_WEIGHT = 0.6  # weight of the recent-days average in the run-rate model


@dataclass
class Forecast:
    spent: float
    budget: float
    days_total: int
    days_elapsed: int
    days_left: int
    avg_daily: float
    projected_runrate: float
    projected_trend: float | None
    projected_total: float
    safe_daily_spend: float
    status: str  # "no data" | "on track" | "at risk" | "over budget" | "completed"
    message: str
    category_projection: dict[str, float] = field(default_factory=dict)


def trip_days(start: date, end: date) -> int:
    return (end - start).days + 1


def daily_series(df: pd.DataFrame, start: date, end: date) -> pd.Series:
    """Spend per calendar day for the whole trip window (zero-filled)."""
    idx = pd.date_range(start, end, freq="D")
    if df.empty:
        return pd.Series(0.0, index=idx)
    # Advance bookings (before the trip) count on day 1, late entries on the last day,
    # so the series always adds up to the total recorded spend.
    days = df["spent_on"].dt.normalize().clip(lower=pd.Timestamp(start), upper=pd.Timestamp(end))
    daily = df.groupby(days)["amount"].sum()
    return daily.reindex(idx, fill_value=0.0)


def forecast_trip(df: pd.DataFrame, start: date, end: date, budget: float, today: date | None = None) -> Forecast:
    today = today or date.today()
    total_days = trip_days(start, end)
    spent = float(df["amount"].sum()) if not df.empty else 0.0

    if today < start:
        elapsed = 0
    else:
        elapsed = min((today - start).days + 1, total_days)
    days_left = max(total_days - elapsed, 0)

    # Trip finished: nothing to predict.
    if today > end:
        status = "completed"
        msg = (f"Trip finished. You spent {spent:,.0f} against a budget of {budget:,.0f} "
               f"({'over' if spent > budget else 'within'} budget).")
        return Forecast(spent, budget, total_days, total_days, 0, spent / total_days, spent, spent, spent,
                        0.0, status, msg, _category_totals(df))

    # Not enough data to project.
    if df.empty or elapsed == 0:
        safe = budget / total_days if total_days else 0.0
        return Forecast(spent, budget, total_days, elapsed, days_left, 0.0, spent, None, spent, safe,
                        "no data", "Add some expenses to see a forecast.", {})

    series = daily_series(df, start, end).iloc[:elapsed]
    avg_daily = float(series.sum()) / elapsed  # spend so far; prepaid future items are in `spent` only

    # --- Model 1: run-rate (overall average blended with the recent average)
    recent_avg = float(series.iloc[-RECENT_DAYS:].mean())
    daily_rate = RECENT_WEIGHT * recent_avg + (1 - RECENT_WEIGHT) * avg_daily if elapsed > 1 else avg_daily
    projected_runrate = spent + daily_rate * days_left

    # --- Model 2: linear trend on cumulative spend (needs >= 3 points to be meaningful)
    projected_trend = None
    if elapsed >= 3:
        x = np.arange(1, elapsed + 1)
        y = series.cumsum().to_numpy()
        slope, intercept = np.polyfit(x, y, 1)
        projected_trend = float(max(slope * total_days + intercept, spent))

    projected_total = (projected_runrate + projected_trend) / 2 if projected_trend is not None else projected_runrate

    safe_daily = max(budget - spent, 0.0) / days_left if days_left else 0.0

    if projected_total > budget * 1.05:
        status = "over budget"
    elif projected_total > budget * 0.9:
        status = "at risk"
    else:
        status = "on track"

    gap = projected_total - budget
    if status == "over budget":
        msg = f"At this pace you will overspend by about {gap:,.0f}. Try keeping daily spend near {safe_daily:,.0f}."
    elif status == "at risk":
        msg = f"You are close to the limit (projected {projected_total:,.0f} of {budget:,.0f}). Safe daily spend: {safe_daily:,.0f}."
    else:
        msg = f"You are on track, projected to finish about {abs(gap):,.0f} under budget."

    # Spread the projected total across categories using the current spending mix.
    cats = _category_totals(df)
    cat_proj = {c: projected_total * (v / spent) for c, v in cats.items()} if spent > 0 else {}

    return Forecast(spent, budget, total_days, elapsed, days_left, avg_daily, projected_runrate,
                    projected_trend, projected_total, safe_daily, status, msg, cat_proj)


def _category_totals(df: pd.DataFrame) -> dict[str, float]:
    if df.empty:
        return {}
    return df.groupby("category")["amount"].sum().sort_values(ascending=False).to_dict()


# --------------------------------------------------------------- new-trip planner
def suggest_budget(history: list[tuple[pd.DataFrame, int]], new_trip_days: int, buffer: float = 0.10) -> dict:
    """Suggest a budget for a new trip from past trips.

    history: list of (expenses DataFrame, number of trip days) for finished/ongoing trips.
    Per-day spend is computed per trip first, then averaged across trips, so one
    long trip does not dominate the estimate.
    """
    per_trip: list[dict[str, float]] = []
    for df, days in history:
        if df.empty or days <= 0:
            continue
        per_trip.append({c: v / days for c, v in df.groupby("category")["amount"].sum().items()})

    if not per_trip or new_trip_days <= 0:
        return {"total": 0.0, "per_day": 0.0, "by_category": {}, "trips_used": 0, "buffer": buffer}

    categories = sorted({c for t in per_trip for c in t})
    avg_per_day = {c: float(np.mean([t.get(c, 0.0) for t in per_trip])) for c in categories}
    base = {c: v * new_trip_days for c, v in avg_per_day.items()}
    by_category = {c: v * (1 + buffer) for c, v in base.items()}
    total = sum(by_category.values())
    return {
        "total": total,
        "per_day": total / new_trip_days,
        "by_category": dict(sorted(by_category.items(), key=lambda kv: -kv[1])),
        "trips_used": len(per_trip),
        "buffer": buffer,
    }
