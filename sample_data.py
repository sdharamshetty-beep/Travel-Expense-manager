"""Demo data so the dashboard and predictions have something to show."""
from __future__ import annotations

from datetime import date, timedelta

import db
from categorizer import suggest_category

# (day offset from trip start, amount, description, payment method)
_PAST_TRIP = [
    (0, 4200, "Train tickets Pune to Goa", "UPI"),
    (0, 3600, "Hotel booking beachside", "Credit Card"),
    (0, 450, "Dinner at beach shack", "Cash"),
    (1, 800, "Scooter rental", "Cash"),
    (1, 300, "Breakfast cafe", "UPI"),
    (1, 650, "Lunch seafood thali", "Cash"),
    (1, 3600, "Hotel booking beachside", "Credit Card"),
    (2, 1200, "Boat ride and water sports", "UPI"),
    (2, 500, "Souvenir shopping market", "Cash"),
    (2, 900, "Dinner restaurant", "Debit Card"),
    (3, 350, "Fuel petrol", "Cash"),
    (3, 600, "Fort entry and guide", "Cash"),
    (3, 700, "Dinner", "UPI"),
    (4, 4200, "Train tickets Goa to Pune", "UPI"),
    (4, 400, "Breakfast", "Cash"),
]

_CURRENT_TRIP = [
    (0, 5200, "Flight tickets", "Credit Card"),
    (0, 1100, "Taxi from airport", "UPI"),
    (0, 600, "Dinner at restaurant", "Cash"),
    (1, 3200, "Hotel room", "Credit Card"),
    (1, 450, "Breakfast cafe", "UPI"),
    (1, 1500, "Museum entry and guide", "UPI"),
    (2, 3200, "Hotel room", "Credit Card"),
    (2, 800, "Lunch", "Cash"),
    (2, 1800, "Souvenir gifts", "Cash"),
    (3, 3200, "Hotel room", "Credit Card"),
    (3, 700, "Local bus tickets", "Cash"),
    (3, 950, "Dinner street food and tea", "Cash"),
]


def _load(trip_id: int, start: date, rows) -> None:
    for offset, amount, desc, pay in rows:
        db.add_expense(trip_id, start + timedelta(days=offset), amount, suggest_category(desc), desc, pay)


def load_sample_data() -> None:
    today = date.today()

    past_start = today - timedelta(days=40)
    past = db.add_trip("Goa Getaway", "Goa", past_start, past_start + timedelta(days=4), 22000)
    _load(past, past_start, _PAST_TRIP)

    cur_start = today - timedelta(days=3)
    current = db.add_trip("Jaipur Weekend", "Jaipur", cur_start, cur_start + timedelta(days=6), 40000)
    _load(current, cur_start, _CURRENT_TRIP)
