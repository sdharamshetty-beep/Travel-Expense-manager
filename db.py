"""SQLite data layer.

Two tables: trips (1) -> expenses (many). Foreign keys are enforced and
deleting a trip cascades to its expenses. Every public function opens a short
connection through a context manager, which is safe with Streamlit's
rerun-on-every-interaction model (no shared connection across threads).
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date

import pandas as pd

DB_PATH = os.getenv("TRAVEL_DB", "travel_expenses.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    destination TEXT NOT NULL DEFAULT '',
    start_date  TEXT NOT NULL,
    end_date    TEXT NOT NULL,
    budget      REAL NOT NULL CHECK (budget >= 0),
    currency    TEXT NOT NULL DEFAULT '₹',
    CHECK (end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS expenses (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id        INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    spent_on       TEXT NOT NULL,
    amount         REAL NOT NULL CHECK (amount > 0),
    category       TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL DEFAULT 'Cash',
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_expenses_trip_date ON expenses(trip_id, spent_on);
"""


@contextmanager
def connect(path: str | None = None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(path: str | None = None) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)


# ----------------------------------------------------------------------- trips
def add_trip(name: str, destination: str, start: date, end: date, budget: float,
             currency: str = "₹", path: str | None = None) -> int:
    name = name.strip()
    if not name:
        raise ValueError("Trip name is required.")
    if end < start:
        raise ValueError("End date cannot be before the start date.")
    if budget < 0:
        raise ValueError("Budget cannot be negative.")
    with connect(path) as conn:
        cur = conn.execute(
            "INSERT INTO trips (name, destination, start_date, end_date, budget, currency) VALUES (?,?,?,?,?,?)",
            (name, destination.strip(), start.isoformat(), end.isoformat(), float(budget), currency),
        )
        return cur.lastrowid


def list_trips(path: str | None = None) -> list[dict]:
    with connect(path) as conn:
        rows = conn.execute("SELECT * FROM trips ORDER BY start_date DESC, id DESC").fetchall()
    return [dict(r) for r in rows]


def get_trip(trip_id: int, path: str | None = None) -> dict | None:
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    return dict(row) if row else None


def update_trip_budget(trip_id: int, budget: float, path: str | None = None) -> None:
    if budget < 0:
        raise ValueError("Budget cannot be negative.")
    with connect(path) as conn:
        conn.execute("UPDATE trips SET budget = ? WHERE id = ?", (float(budget), trip_id))


def delete_trip(trip_id: int, path: str | None = None) -> None:
    with connect(path) as conn:
        conn.execute("DELETE FROM trips WHERE id = ?", (trip_id,))


# -------------------------------------------------------------------- expenses
def add_expense(trip_id: int, spent_on: date, amount: float, category: str,
                description: str = "", payment_method: str = "Cash", path: str | None = None) -> int:
    if amount is None or amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    with connect(path) as conn:
        cur = conn.execute(
            "INSERT INTO expenses (trip_id, spent_on, amount, category, description, payment_method) "
            "VALUES (?,?,?,?,?,?)",
            (trip_id, spent_on.isoformat(), float(amount), category, description.strip(), payment_method),
        )
        return cur.lastrowid


def update_expense(expense_id: int, spent_on: date, amount: float, category: str,
                   description: str, payment_method: str, path: str | None = None) -> None:
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    with connect(path) as conn:
        conn.execute(
            "UPDATE expenses SET spent_on=?, amount=?, category=?, description=?, payment_method=? WHERE id=?",
            (spent_on.isoformat(), float(amount), category, description.strip(), payment_method, expense_id),
        )


def delete_expense(expense_id: int, path: str | None = None) -> None:
    with connect(path) as conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))


def expenses_df(trip_id: int | None = None, path: str | None = None) -> pd.DataFrame:
    """Return expenses as a DataFrame (one trip, or all trips when trip_id is None)."""
    query = "SELECT id, trip_id, spent_on, amount, category, description, payment_method FROM expenses"
    params: tuple = ()
    if trip_id is not None:
        query += " WHERE trip_id = ?"
        params = (trip_id,)
    query += " ORDER BY spent_on, id"
    with connect(path) as conn:
        df = pd.read_sql_query(query, conn, params=params)
    df["spent_on"] = pd.to_datetime(df["spent_on"])
    return df
