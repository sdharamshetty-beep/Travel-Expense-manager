"""Travel Expense Manager - Streamlit UI.   Run:  streamlit run app.py

The app follows a guided sequence:
    Home -> 1 Create Trip -> 2 Add Expense -> 3 Expenses -> 4 Dashboard -> 5 Budget Prediction
Every page has Back / Next buttons, so you can walk through it step by step
(or jump anywhere from the sidebar).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import db
import predictor
import sample_data
import ui
from categorizer import CATEGORIES, PAYMENT_METHODS, suggest_category

st.set_page_config(page_title="Travel Expense Manager", page_icon="🧳", layout="wide")
ui.inject_css()
db.init_db()

# The order of this list IS the workflow order.
PAGES = [
    "🏠 Home",
    "1️⃣ Create Trip",
    "2️⃣ Add Expense",
    "3️⃣ Expenses",
    "4️⃣ Dashboard",
    "5️⃣ Budget Prediction",
]
HOME, CREATE, ADD, LIST, DASH, PREDICT = PAGES
CURRENCIES = ["₹", "$", "€", "£"]
BANNER = str(Path(__file__).parent / "assets" / "travel_banner.jpg")

QUICK_PICKS = {  # button label -> description it fills in
    "🚕 Cab": "Cab ride",
    "🍽️ Meal": "Lunch at restaurant",
    "🏨 Hotel": "Hotel booking",
    "🎟️ Ticket": "Museum entry ticket",
    "🛍️ Shopping": "Souvenir shopping",
    "💊 Medicine": "Pharmacy medicine",
}


# --------------------------------------------------------------------- helpers
def money(value: float, cur: str) -> str:
    return f"{cur}{value:,.0f}"


def d(text: str) -> date:
    return date.fromisoformat(text)


def go(page: str) -> None:
    """Button callback: jump to a page (callbacks run before the next rerun)."""
    st.session_state["page"] = page


def goto_after_rerun(page: str, flash: str | None = None, trip_id: int | None = None) -> None:
    """Used from inside page code (after widgets exist): apply on the next run, then rerun."""
    st.session_state["_goto"] = page
    if flash:
        st.session_state["_flash"] = flash
    if trip_id is not None:
        st.session_state["_select_trip"] = trip_id
    st.rerun()


def load_sample() -> None:
    sample_data.load_sample_data()
    st.session_state["trip_id"] = max(t["id"] for t in db.list_trips())
    st.session_state["page"] = DASH
    st.session_state["_flash"] = "Sample data loaded. Here is your dashboard."


def fill_description(text: str) -> None:
    st.session_state["exp_desc"] = text


def step_tracker(current: str) -> None:
    ui.step_tracker(PAGES, current)


def nav_footer(current: str) -> None:
    """Back / Next buttons at the bottom of each page."""
    i = PAGES.index(current)
    st.divider()
    left, _, right = st.columns([1, 3, 1])
    if i > 0:
        left.button(f"← {PAGES[i - 1]}", key=f"back_{i}", on_click=go, args=(PAGES[i - 1],))
    if i < len(PAGES) - 1:
        right.button(f"{PAGES[i + 1]} →", key=f"next_{i}", on_click=go, args=(PAGES[i + 1],), type="primary")


# ------------------------------------------------- pending navigation / sidebar
if "page" not in st.session_state:
    st.session_state["page"] = HOME
if "_goto" in st.session_state:
    st.session_state["page"] = st.session_state.pop("_goto")
if "_select_trip" in st.session_state:
    st.session_state["trip_id"] = st.session_state.pop("_select_trip")
if "_flash" in st.session_state:
    st.toast(st.session_state.pop("_flash"), icon="✅")

trips = db.list_trips()
trip_ids = [t["id"] for t in trips]
if st.session_state.get("trip_id") not in trip_ids:
    st.session_state.pop("trip_id", None)

ui.brand()
page = st.sidebar.radio("Go to", PAGES, key="page")

trip = None
if trips:
    labels = {t["id"]: f"{t['name']} ({t['start_date']} → {t['end_date']})" for t in trips}
    selected_id = st.sidebar.selectbox("Active trip", trip_ids, format_func=labels.get, key="trip_id")
    trip = db.get_trip(selected_id)

st.sidebar.divider()
st.sidebar.button("🎁 Load sample data", on_click=load_sample)


def require_trip() -> dict:
    if trip is None:
        st.info("No trips yet. Start with **1️⃣ Create Trip**, or load sample data.")
        c1, c2, _ = st.columns([1, 1, 3])
        c1.button("🗺️ Create a trip", key="req_create", on_click=go, args=(CREATE,), type="primary")
        c2.button("🎁 Load sample data", key="req_sample", on_click=load_sample)
        st.stop()
    return trip


# ------------------------------------------------------------------------ home
def page_home() -> None:
    ui.hero(
        BANNER,
        eyebrow="Smart travel budgeting",
        title_html="Plan it. Track it.<br><em>Stay in budget.</em>",
        subtitle="Log every rupee you spend on the road, let the app categorise it, "
                 "and see early whether the trip will finish within budget.",
        chips=["🗂️ Auto-categorise", "📊 Live dashboard", "🔮 Budget forecast"],
    )

    all_expenses = db.expenses_df()
    has_trip, has_expense = bool(trips), not all_expenses.empty

    m1, m2, m3 = st.columns(3)
    m1.metric("Trips", len(trips))
    m2.metric("Expenses logged", len(all_expenses))
    m3.metric("Total spent (all trips)", f"{all_expenses['amount'].sum():,.0f}" if has_expense else "0")

    st.subheader("Get started")
    b1, b2, b3, _ = st.columns([1.3, 1.3, 1.3, 2])
    b1.button("🗺️ Create a trip", on_click=go, args=(CREATE,), type="primary")
    b2.button("🎁 Try sample data", on_click=load_sample)
    b3.button("📊 Open dashboard", on_click=go, args=(DASH,), disabled=not has_trip)

    st.subheader("Your progress")
    st.checkbox("Step 1 - Create a trip", value=has_trip, disabled=True)
    st.checkbox("Step 2 - Add your first expense", value=has_expense, disabled=True)
    st.checkbox("Step 3 - Review the dashboard and prediction", value=has_trip and has_expense, disabled=True)
    st.caption("Tip: the sidebar and the Back / Next buttons on every page follow the same order.")


# ------------------------------------------------------------------ 1. trips
def page_create_trip() -> None:
    step_tracker(CREATE)
    st.header("Create a trip")
    with st.form("add_trip", clear_on_submit=True):
        c1, c2 = st.columns(2)
        name = c1.text_input("Trip name", placeholder="Goa Getaway")
        destination = c2.text_input("Destination")
        c3, c4, c5, c6 = st.columns(4)
        start = c3.date_input("Start date", value=date.today())
        end = c4.date_input("End date", value=date.today())
        budget = c5.number_input("Budget", min_value=0.0, step=1000.0)
        currency = c6.selectbox("Currency", CURRENCIES)
        create = st.form_submit_button("✨ Create trip and continue", type="primary")

    if create:
        try:
            new_id = db.add_trip(name, destination, start, end, budget, currency)
        except ValueError as exc:
            st.error(str(exc))
        else:
            goto_after_rerun(ADD, f"Trip '{name.strip()}' created. Now add your first expense.", new_id)

    if trips:
        st.subheader("Your trips")
        overview = pd.DataFrame([{
            "ID": tr["id"], "Name": tr["name"], "Destination": tr["destination"],
            "Start": tr["start_date"], "End": tr["end_date"],
            "Budget": f"{tr['currency']}{tr['budget']:,.0f}",
        } for tr in trips])
        st.dataframe(overview, hide_index=True)

        with st.expander("⚙️ Manage selected trip"):
            t = require_trip()
            new_budget = st.number_input("Change budget", min_value=0.0, value=float(t["budget"]), step=1000.0)
            if st.button("💾 Update budget"):
                db.update_trip_budget(t["id"], new_budget)
                st.session_state["_flash"] = "Budget updated."
                st.rerun()
            confirm = st.checkbox(f"Yes, permanently delete '{t['name']}' and all its expenses")
            if st.button("🗑️ Delete trip", disabled=not confirm):
                db.delete_trip(t["id"])
                st.session_state["_flash"] = "Trip deleted."
                st.rerun()
    nav_footer(CREATE)


# ------------------------------------------------------------ 2. add expense
def page_add_expense() -> None:
    t = require_trip()
    cur, start, end = t["currency"], d(t["start_date"]), d(t["end_date"])
    step_tracker(ADD)
    st.header("Add expense")
    st.caption(f"Trip: {t['name']} ({start} → {end})")

    st.write("**Quick picks** - tap one to fill in the description:")
    cols = st.columns(len(QUICK_PICKS))
    for col, (label, text) in zip(cols, QUICK_PICKS.items()):
        col.button(label, key=f"qp_{label}", on_click=fill_description, args=(text,))

    with st.form("add_expense", clear_on_submit=True):
        col1, col2 = st.columns(2)
        spent_on = col1.date_input("Date", value=min(max(date.today(), start), end))
        amount = col2.number_input(f"Amount ({cur})", min_value=0.0, step=50.0, format="%.2f")
        description = st.text_input("Description", key="exp_desc",
                                    placeholder="e.g. Uber to airport, hotel booking, dinner")
        col3, col4 = st.columns(2)
        category = col3.selectbox("Category", ["Auto-detect"] + list(CATEGORIES))
        payment = col4.selectbox("Payment method", PAYMENT_METHODS)
        submitted = st.form_submit_button("💾 Save expense", type="primary")

    if submitted:
        if amount <= 0:
            st.error("Enter an amount greater than zero.")
        else:
            final_category = suggest_category(description) if category == "Auto-detect" else category
            db.add_expense(t["id"], spent_on, amount, final_category, description, payment)
            st.success(f"Saved {money(amount, cur)} under **{final_category}**. Add another, or continue below.")
            st.toast(f"{money(amount, cur)} added to {final_category}", icon="💸")
            if not (start <= spent_on <= end):
                st.info("This date is outside the trip dates (fine for advance bookings).")
    nav_footer(ADD)


# -------------------------------------------------------------- 3. expenses
def page_expenses() -> None:
    t = require_trip()
    cur = t["currency"]
    step_tracker(LIST)
    st.header("Expenses")
    df = db.expenses_df(t["id"])
    if df.empty:
        st.info("No expenses recorded for this trip yet.")
        st.button("➕ Add the first expense", on_click=go, args=(ADD,), type="primary")
        nav_footer(LIST)
        return

    f1, f2, f3 = st.columns([2, 2, 1])
    cats = f1.multiselect("Category", sorted(df["category"].unique()))
    search = f2.text_input("Search description")
    order = f3.selectbox("Sort by", ["Newest", "Oldest", "Highest", "Lowest"])
    view = df.copy()
    if cats:
        view = view[view["category"].isin(cats)]
    if search:
        view = view[view["description"].str.contains(search, case=False, na=False)]
    view = {
        "Newest": view.sort_values("spent_on", ascending=False),
        "Oldest": view.sort_values("spent_on"),
        "Highest": view.sort_values("amount", ascending=False),
        "Lowest": view.sort_values("amount"),
    }[order]

    st.caption(f"{len(view)} expense(s) · total {money(view['amount'].sum(), cur)}")
    shown = view.drop(columns=["trip_id"]).rename(columns={
        "id": "ID", "spent_on": "Date", "amount": "Amount", "category": "Category",
        "description": "Description", "payment_method": "Payment"})
    shown["Date"] = shown["Date"].dt.date
    st.dataframe(shown, hide_index=True)
    st.download_button("⬇️ Download CSV", shown.to_csv(index=False).encode("utf-8"),
                       file_name=f"{t['name'].replace(' ', '_')}_expenses.csv", mime="text/csv")

    with st.expander("✏️ Edit or delete an expense"):
        ids = df["id"].tolist()
        chosen = st.selectbox(
            "Choose an expense", ids,
            format_func=lambda i: "{} · {} · {}".format(
                df.loc[df["id"] == i, "spent_on"].iloc[0].date(),
                money(df.loc[df["id"] == i, "amount"].iloc[0], cur),
                df.loc[df["id"] == i, "description"].iloc[0] or "(no description)"))
        row = df[df["id"] == chosen].iloc[0]

        with st.form("edit_expense"):
            c1, c2 = st.columns(2)
            new_date = c1.date_input("Date", value=row["spent_on"].date())
            new_amount = c2.number_input("Amount", min_value=0.0, value=float(row["amount"]), step=50.0)
            new_desc = st.text_input("Description", value=row["description"])
            c3, c4 = st.columns(2)
            cat_list = list(CATEGORIES)
            new_cat = c3.selectbox("Category", cat_list, index=cat_list.index(row["category"]) if row["category"] in cat_list else len(cat_list) - 1)
            new_pay = c4.selectbox("Payment", PAYMENT_METHODS, index=PAYMENT_METHODS.index(row["payment_method"]) if row["payment_method"] in PAYMENT_METHODS else 0)
            confirm_delete = st.checkbox("Tick to confirm before pressing Delete")
            b1, b2 = st.columns(2)
            update = b1.form_submit_button("💾 Update", type="primary")
            remove = b2.form_submit_button("🗑️ Delete")

        if update:
            if new_amount <= 0:
                st.error("Amount must be greater than zero.")
            else:
                db.update_expense(int(chosen), new_date, new_amount, new_cat, new_desc, new_pay)
                st.session_state["_flash"] = "Expense updated."
                st.rerun()
        if remove:
            if confirm_delete:
                db.delete_expense(int(chosen))
                st.session_state["_flash"] = "Expense deleted."
                st.rerun()
            else:
                st.warning("Tick the confirmation box first.")
    nav_footer(LIST)


# ------------------------------------------------------------- 4. dashboard
@st.dialog("➕ Quick add expense")
def quick_add_dialog(t: dict) -> None:
    cur, start, end = t["currency"], d(t["start_date"]), d(t["end_date"])
    spent_on = st.date_input("Date", value=min(max(date.today(), start), end))
    amount = st.number_input(f"Amount ({cur})", min_value=0.0, step=50.0, format="%.2f")
    description = st.text_input("Description", placeholder="e.g. Dinner at dhaba")
    payment = st.selectbox("Payment method", PAYMENT_METHODS)
    if st.button("💾 Save", type="primary"):
        if amount <= 0:
            st.error("Enter an amount greater than zero.")
        else:
            category = suggest_category(description)
            db.add_expense(t["id"], spent_on, amount, category, description, payment)
            st.session_state["_flash"] = f"{money(amount, cur)} saved under {category}."
            st.rerun()


def page_dashboard() -> None:
    t = require_trip()
    cur, start, end = t["currency"], d(t["start_date"]), d(t["end_date"])
    step_tracker(DASH)
    df = db.expenses_df(t["id"])
    fc = predictor.forecast_trip(df, start, end, t["budget"])

    st.header(f"{t['name']}  ·  {t['destination']}")

    a1, a2, a3, _ = st.columns([1.2, 1.2, 1.4, 2])
    if a1.button("➕ Quick add", type="primary"):
        quick_add_dialog(t)
    a2.button("🧾 All expenses", on_click=go, args=(LIST,))
    a3.button("🔮 Will I stay in budget?", on_click=go, args=(PREDICT,))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Budget", money(t["budget"], cur))
    c2.metric("Spent", money(fc.spent, cur))
    c3.metric("Remaining", money(t["budget"] - fc.spent, cur))
    c4.metric("Budget used", f"{(fc.spent / t['budget'] * 100) if t['budget'] else 0:.0f}%")
    st.progress(min(fc.spent / t["budget"], 1.0) if t["budget"] else 0.0)

    banner = {"on track": st.success, "completed": st.info, "no data": st.info,
              "at risk": st.warning, "over budget": st.error}[fc.status]
    banner(f"**{fc.status.title()}** - {fc.message}")

    if df.empty:
        nav_footer(DASH)
        return

    # interactive controls for the charts
    k1, k2 = st.columns([3, 2])
    picked = k1.multiselect("Filter charts by category", sorted(df["category"].unique()))
    chart_kind = k2.radio("Daily chart style", ["Bar", "Line", "Area"], horizontal=True)
    cdf = df[df["category"].isin(picked)] if picked else df

    left, right = st.columns(2)
    with left:
        st.subheader("Spending by category")
        st.bar_chart(cdf.groupby("category")["amount"].sum().sort_values(ascending=False))
    with right:
        st.subheader("Cumulative spend vs budget")
        daily_all = predictor.daily_series(cdf, start, end)
        upto = pd.Timestamp(min(date.today(), end))
        cum = daily_all.loc[:upto].cumsum()
        st.line_chart(pd.DataFrame({"Spent": cum, "Budget": float(t["budget"])}))

    st.subheader("Daily spending")
    daily = predictor.daily_series(cdf, start, end).rename("Spent per day")
    {"Bar": st.bar_chart, "Line": st.line_chart, "Area": st.area_chart}[chart_kind](daily)
    nav_footer(DASH)


# ------------------------------------------------------------ 5. prediction
def apply_budget(trip_id: int, amount: float) -> None:
    db.update_trip_budget(trip_id, amount)
    st.session_state["_flash"] = f"Budget set to {amount:,.0f}."


def page_prediction() -> None:
    t = require_trip()
    cur, start, end = t["currency"], d(t["start_date"]), d(t["end_date"])
    step_tracker(PREDICT)
    st.header("Budget prediction")
    tab1, tab2 = st.tabs(["Will I stay within budget?", "Plan a new trip"])

    with tab1:
        df = db.expenses_df(t["id"])
        fc = predictor.forecast_trip(df, start, end, t["budget"])
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Projected total", money(fc.projected_total, cur), delta=money(fc.projected_total - t["budget"], cur) + " vs budget", delta_color="inverse")
        m2.metric("Avg per day so far", money(fc.avg_daily, cur))
        m3.metric("Safe daily spend", money(fc.safe_daily_spend, cur))
        m4.metric("Days left", fc.days_left)
        banner = {"on track": st.success, "completed": st.info, "no data": st.info,
                  "at risk": st.warning, "over budget": st.error}[fc.status]
        banner(f"**{fc.status.title()}** - {fc.message}")

        if fc.status not in ("no data",):
            st.caption(
                f"Run-rate model: {money(fc.projected_runrate, cur)}"
                + (f" · Trend model (linear regression): {money(fc.projected_trend, cur)}" if fc.projected_trend is not None else " · Trend model needs 3+ days of data")
            )
            if fc.status in ("at risk", "over budget"):
                st.button(f"📈 Raise budget to projected {money(fc.projected_total, cur)}",
                          on_click=apply_budget, args=(t["id"], float(round(fc.projected_total))))
        if fc.category_projection:
            st.subheader("Projected spend by category")
            proj = pd.DataFrame({"Projected": fc.category_projection,
                                 "Spent so far": df.groupby("category")["amount"].sum()}).fillna(0)
            st.bar_chart(proj)

    with tab2:
        st.write("Uses your spending on past trips (average per day, per category) to suggest a budget.")
        c1, c2 = st.columns(2)
        days = c1.number_input("Trip length (days)", min_value=1, value=5, step=1)
        buffer_pct = c2.slider("Safety buffer", 0, 30, 10, format="%d%%")

        history = []
        for tr in trips:
            tdf = db.expenses_df(tr["id"])
            history.append((tdf, predictor.trip_days(d(tr["start_date"]), d(tr["end_date"]))))
        s = predictor.suggest_budget(history, int(days), buffer_pct / 100)

        if s["trips_used"] == 0:
            st.info("Add expenses to at least one trip to get a suggestion.")
        else:
            a, b = st.columns(2)
            a.metric("Suggested budget", money(s["total"], cur))
            b.metric("Per day", money(s["per_day"], cur))
            st.caption(f"Based on {s['trips_used']} trip(s), including a {buffer_pct}% buffer.")
            table = pd.DataFrame({"Suggested": s["by_category"]})
            st.bar_chart(table)
            st.dataframe(table.round(0))
            st.button("✅ Use this as the active trip's budget", on_click=apply_budget,
                      args=(t["id"], float(round(s["total"]))))
    nav_footer(PREDICT)


{
    HOME: page_home,
    CREATE: page_create_trip,
    ADD: page_add_expense,
    LIST: page_expenses,
    DASH: page_dashboard,
    PREDICT: page_prediction,
}[page]()
