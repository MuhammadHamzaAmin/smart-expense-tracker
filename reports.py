"""Report and insight calculations for the Expense Tracker.

Kept separate from the database and the UI so every calculation here can be
unit-tested on its own — and explained easily in an interview.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date

from database import Expense


def total_spent(expenses: list[Expense]) -> float:
    return round(sum(e.amount for e in expenses), 2)


def category_breakdown(expenses: list[Expense]) -> list[tuple[str, float, float]]:
    """Return [(category, amount, percent_of_total)] sorted biggest first."""
    totals: dict[str, float] = defaultdict(float)
    for e in expenses:
        totals[e.category] += e.amount
    grand = sum(totals.values())
    if grand == 0:
        return []
    rows = [(cat, round(amt, 2), round(amt / grand * 100, 1))
            for cat, amt in totals.items()]
    return sorted(rows, key=lambda r: r[1], reverse=True)


def budget_status(spent: float, budget: float | None) -> dict:
    """Describe how spending compares with the monthly budget.

    status is one of: "no-budget", "ok", "warning" (>=80% used),
    "over" (budget exceeded).
    """
    if not budget:
        return {"status": "no-budget", "percent": 0.0, "remaining": None}
    percent = round(spent / budget * 100, 1)
    if spent > budget:
        status = "over"
    elif percent >= 80:
        status = "warning"
    else:
        status = "ok"
    return {"status": status, "percent": percent,
            "remaining": round(budget - spent, 2)}


def daily_average(expenses: list[Expense], month: str,
                  today: date | None = None) -> float:
    """Average spend per day so far in the given month (YYYY-MM)."""
    today = today or date.today()
    if month == today.strftime("%Y-%m"):
        days = today.day
    else:
        year, mon = int(month[:4]), int(month[5:7])
        days = calendar.monthrange(year, mon)[1]
    return round(total_spent(expenses) / max(days, 1), 2)


def forecast_month_end(expenses: list[Expense], month: str,
                       today: date | None = None) -> float:
    """Predict the month-end total if spending continues at today's pace."""
    today = today or date.today()
    year, mon = int(month[:4]), int(month[5:7])
    days_in_month = calendar.monthrange(year, mon)[1]
    return round(daily_average(expenses, month, today) * days_in_month, 2)


def biggest_expense(expenses: list[Expense]) -> Expense | None:
    return max(expenses, key=lambda e: e.amount, default=None)


def weekend_vs_weekday(expenses: list[Expense]) -> dict:
    """Compare weekend and weekday spending — a small 'smart insight'."""
    weekend = weekday = 0.0
    for e in expenses:
        if date.fromisoformat(e.spent_on).weekday() >= 5:  # Sat/Sun
            weekend += e.amount
        else:
            weekday += e.amount
    return {"weekend": round(weekend, 2), "weekday": round(weekday, 2)}


def smart_insights(expenses: list[Expense], month: str,
                   budget: float | None,
                   today: date | None = None) -> list[str]:
    """Generate short, human-readable insights from the month's data."""
    if not expenses:
        return ["No expenses yet this month. Add your first one!"]

    insights: list[str] = []
    breakdown = category_breakdown(expenses)
    top_cat, top_amt, top_pct = breakdown[0]
    insights.append(
        f"Your biggest spending category is {top_cat} "
        f"(Rs {top_amt:,.0f}, {top_pct}% of the month)."
    )

    big = biggest_expense(expenses)
    if big:
        insights.append(
            f"Largest single expense: {big.title} — Rs {big.amount:,.0f} "
            f"on {big.spent_on}."
        )

    forecast = forecast_month_end(expenses, month, today)
    insights.append(
        f"At your current pace you will spend about Rs {forecast:,.0f} "
        f"by the end of the month."
    )
    if budget and forecast > budget:
        insights.append(
            f"Warning: that forecast is Rs {forecast - budget:,.0f} over "
            f"your Rs {budget:,.0f} budget. Slow down a little!"
        )
    elif budget:
        insights.append(
            f"Good news: your forecast is inside your Rs {budget:,.0f} budget."
        )

    split = weekend_vs_weekday(expenses)
    if split["weekend"] > split["weekday"] and split["weekend"] > 0:
        insights.append(
            "You spend more on weekends than weekdays — weekend plans "
            "are where the money goes."
        )
    return insights
