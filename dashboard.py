#!/usr/bin/env python3
"""Web dashboard for the Expense Tracker.

A polished local web UI built with only the Python standard library
(``http.server``) — no Flask, no pip installs, no external CDN. Charts are
inline SVG generated in Python, so the page works fully offline.

Run it:
    python3 expense_tracker.py dashboard          # http://127.0.0.1:8765
    python3 dashboard.py --port 9000

Pages:  /  overview   /charts   /expenses   /budget
Forms on the pages add expenses and set the budget for real — everything
reads and writes the same SQLite database as the CLI.
"""

from __future__ import annotations

import argparse
import calendar
import html
import math
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from database import CATEGORIES, Expense, ExpenseDB
import reports

CATEGORY_COLORS = {
    "Food": "#f59e0b",
    "Transport": "#38bdf8",
    "Education": "#a78bfa",
    "Shopping": "#f472b6",
    "Entertainment": "#fb7185",
    "Bills": "#34d399",
    "Health": "#4ade80",
    "Other": "#94a3b8",
}

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif;
       background: #0b1220; color: #e2e8f0; }
.wrap { width: 1240px; margin: 0 auto; padding: 28px 24px 40px; }
header { background: linear-gradient(120deg, #0ea5e9, #6366f1 55%, #a855f7);
         border-radius: 20px; padding: 26px 32px; color: #fff;
         display: flex; justify-content: space-between; align-items: center; }
header h1 { font-size: 32px; letter-spacing: .3px; }
header p { opacity: .92; margin-top: 4px; font-size: 15px; }
.badge { background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
         padding: 8px 16px; border-radius: 999px; font-size: 14px; font-weight: 600; }
nav { display: flex; gap: 10px; margin: 20px 0; }
nav a { color: #cbd5e1; text-decoration: none; padding: 10px 22px; border-radius: 999px;
        background: #16213a; border: 1px solid #24365e; font-weight: 600; font-size: 15px; }
nav a.active { background: #2563eb; color: #fff; border-color: #2563eb; }
.grid { display: flex; gap: 18px; }
.grid > * { flex: 1; }
.card { background: #111c33; border: 1px solid #1f2f52; border-radius: 18px;
        padding: 22px 24px; }
.card h2 { font-size: 18px; margin-bottom: 14px; color: #f1f5f9; }
.stat .label { font-size: 13px; text-transform: uppercase; letter-spacing: 1.2px;
               color: #7d8fb3; font-weight: 700; }
.stat .value { font-size: 34px; font-weight: 800; margin: 8px 0 4px; color: #fff; }
.stat .sub { font-size: 14px; color: #94a3b8; }
.green { color: #4ade80 !important; } .amber { color: #fbbf24 !important; }
.red { color: #f87171 !important; } .sky { color: #38bdf8 !important; }
.mt { margin-top: 18px; }
.legend { margin-top: 10px; }
.legend div { display: flex; justify-content: space-between; padding: 5px 0;
              font-size: 15px; border-bottom: 1px solid #1b2947; }
.dot { display: inline-block; width: 12px; height: 12px; border-radius: 3px;
       margin-right: 9px; }
.bar-row { display: flex; align-items: center; gap: 12px; margin: 11px 0; font-size: 15px; }
.bar-row .name { width: 130px; color: #cbd5e1; font-weight: 600; }
.track { flex: 1; height: 16px; background: #1b2947; border-radius: 999px; overflow: hidden; }
.fill { height: 16px; border-radius: 999px; }
.bar-row .amt { width: 150px; text-align: right; color: #e2e8f0; font-weight: 600; }
table { width: 100%; border-collapse: collapse; font-size: 15px; }
th { text-align: left; color: #7d8fb3; text-transform: uppercase; font-size: 12px;
     letter-spacing: 1px; padding: 10px 8px; border-bottom: 2px solid #24365e; }
td { padding: 11px 8px; border-bottom: 1px solid #1b2947; }
td.amt, th.amt { text-align: right; font-weight: 700; }
.pill { padding: 3px 12px; border-radius: 999px; font-size: 13px; font-weight: 700;
        color: #0b1220; }
.insight { display: flex; gap: 14px; background: #16213a; border: 1px solid #24365e;
           border-radius: 14px; padding: 16px 18px; margin-bottom: 12px; font-size: 16px;
           line-height: 1.45; }
.insight .icon { font-size: 22px; }
.alert { border-radius: 14px; padding: 16px 20px; font-size: 17px; font-weight: 700;
         margin-bottom: 18px; }
.alert.ok { background: #052e1b; color: #4ade80; border: 1px solid #166534; }
.alert.warning { background: #33240a; color: #fbbf24; border: 1px solid #92400e; }
.alert.over { background: #3b0d0d; color: #f87171; border: 1px solid #991b1b; }
form.add { display: flex; gap: 10px; flex-wrap: wrap; }
input, select { background: #0b1220; border: 1px solid #2b4066; color: #e2e8f0;
                border-radius: 10px; padding: 12px 14px; font-size: 15px; }
input, select, button { height: 48px; vertical-align: middle; }
button { background: #2563eb; color: #fff; border: 0; border-radius: 10px;
         padding: 12px 26px; font-size: 15px; font-weight: 700; cursor: pointer; }
.center { text-align: center; }
footer { text-align: center; color: #64748b; margin-top: 28px; font-size: 14px; }
.big-ring { display: flex; align-items: center; gap: 30px; }
"""


def money(amount: float) -> str:
    return f"Rs {amount:,.0f}"


def esc(text: object) -> str:
    return html.escape(str(text))


# --------------------------------------------------------------------- charts
def donut_svg(breakdown: list[tuple[str, float, float]], size: int = 240) -> str:
    """SVG donut chart from [(category, amount, percent)] — pure Python math."""
    if not breakdown:
        return "<p>No data yet.</p>"
    cx = cy = size / 2
    r_outer, r_inner = size * 0.42, size * 0.27
    total = sum(pct for _c, _a, pct in breakdown) or 100
    angle = -90.0  # start at the top, sweep clockwise
    segments = []
    for category, _amount, percent in breakdown:
        sweep = 360 * percent / total
        a0, a1 = math.radians(angle), math.radians(angle + sweep - 1.2)
        large = 1 if sweep > 180 else 0
        def pt(r, a):
            return f"{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}"
        color = CATEGORY_COLORS.get(category, "#94a3b8")
        segments.append(
            f'<path d="M {pt(r_outer, a0)} A {r_outer} {r_outer} 0 {large} 1 '
            f'{pt(r_outer, a1)} L {pt(r_inner, a1)} A {r_inner} {r_inner} 0 '
            f'{large} 0 {pt(r_inner, a0)} Z" fill="{color}"/>'
        )
        angle += sweep
    top_cat, _amt, top_pct = breakdown[0]
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
        + "".join(segments)
        + f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" fill="#f1f5f9" '
          f'font-size="26" font-weight="800">{top_pct:.0f}%</text>'
        + f'<text x="{cx}" y="{cy + 24}" text-anchor="middle" fill="#94a3b8" '
          f'font-size="15">{esc(top_cat)}</text></svg>'
    )


def ring_svg(percent: float, status: str, size: int = 210) -> str:
    """Budget progress ring; colour follows ok / warning / over."""
    color = {"ok": "#4ade80", "warning": "#fbbf24", "over": "#f87171"}.get(
        status, "#38bdf8")
    r, cx, cy = 78, size // 2, size // 2
    circumference = 2 * math.pi * r
    filled = circumference * min(percent, 100) / 100
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1b2947" '
        f'stroke-width="20"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
        f'stroke-width="20" stroke-linecap="round" '
        f'stroke-dasharray="{filled:.1f} {circumference:.1f}" '
        f'stroke-dashoffset="{circumference * 0.25:.1f}"/>'
        f'<text x="{cx}" y="{cy + 2}" text-anchor="middle" fill="#f1f5f9" '
        f'font-size="34" font-weight="800">{percent:.0f}%</text>'
        f'<text x="{cx}" y="{cy + 28}" text-anchor="middle" fill="#94a3b8" '
        f'font-size="14">of budget used</text></svg>'
    )


def daily_bars_svg(expenses: list[Expense], month: str,
                   width: int = 1120, height: int = 250) -> str:
    """Bar chart of spending per day of the month."""
    year, mon = int(month[:4]), int(month[5:7])
    days = calendar.monthrange(year, mon)[1]
    per_day = [0.0] * (days + 1)
    for e in expenses:
        per_day[int(e.spent_on[8:10])] += e.amount
    peak = max(per_day[1:], default=0) or 1
    slot = width / days
    bars = []
    for day in range(1, days + 1):
        h = (height - 46) * per_day[day] / peak
        x = (day - 1) * slot + 3
        y = height - 26 - h
        color = "#f59e0b" if per_day[day] == peak else "#38bdf8"
        if per_day[day] > 0:
            bars.append(
                f'<rect x="{x:.0f}" y="{y:.0f}" width="{slot - 6:.0f}" '
                f'height="{h:.0f}" rx="4" fill="{color}"/>'
                f'<text x="{x + (slot - 6) / 2:.0f}" y="{y - 6:.0f}" '
                f'text-anchor="middle" fill="#cbd5e1" font-size="11">'
                f'{per_day[day]:,.0f}</text>'
            )
        if day % 2 == 1 or day == days:
            bars.append(
                f'<text x="{x + (slot - 6) / 2:.0f}" y="{height - 6}" '
                f'text-anchor="middle" fill="#7d8fb3" font-size="12">{day}</text>'
            )
    return (f'<svg width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">' + "".join(bars) + "</svg>")


# ---------------------------------------------------------------------- pages
def _layout(title: str, active: str, body: str, month: str) -> str:
    month_name = date(int(month[:4]), int(month[5:7]), 1).strftime("%B %Y")
    nav = "".join(
        f'<a href="{href}" class="{"active" if key == active else ""}">{label}</a>'
        for key, href, label in [
            ("overview", "/", "Overview"), ("charts", "/charts", "Charts"),
            ("expenses", "/expenses", "Expenses"), ("budget", "/budget", "Budget"),
        ]
    )
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{esc(title)} · Smart Expense Tracker</title><style>{CSS}</style></head>
<body><div class="wrap">
<header><div><h1>💰 Smart Expense Tracker</h1>
<p>Where did my money go this month? — answered at a glance.</p></div>
<div class="badge">{month_name}</div></header>
<nav>{nav}</nav>
{body}
<footer>Built by Muhammad Hamza Amin · BSCS, Government College University, Lahore
· Python + SQLite · zero external libraries</footer>
</div></body></html>"""


def _alert_html(status: dict, budget: float | None) -> str:
    if status["status"] == "over":
        return (f'<div class="alert over">🚨 Over budget by '
                f'{money(-status["remaining"])} — time to pause non-essential '
                f'spending.</div>')
    if status["status"] == "warning":
        return (f'<div class="alert warning">⚠️ Budget warning: only '
                f'{money(status["remaining"])} left for the rest of the month.</div>')
    if status["status"] == "ok":
        return (f'<div class="alert ok">✅ On track — {money(status["remaining"])} '
                f'of your {money(budget or 0)} budget still remaining.</div>')
    return ""


def _stats_row(expenses: list[Expense], month: str, budget: float | None) -> str:
    spent = reports.total_spent(expenses)
    status = reports.budget_status(spent, budget)
    remaining = status["remaining"]
    rem_class = "red" if (remaining or 0) < 0 else "green"
    forecast = reports.forecast_month_end(expenses, month)
    fc_class = "red" if budget and forecast > budget else "sky"
    return f"""<div class="grid">
<div class="card stat"><div class="label">Total spent</div>
<div class="value">{money(spent)}</div><div class="sub">{len(expenses)} expenses</div></div>
<div class="card stat"><div class="label">Budget remaining</div>
<div class="value {rem_class}">{money(remaining) if remaining is not None else '—'}</div>
<div class="sub">of {money(budget) if budget else 'no budget set'}</div></div>
<div class="card stat"><div class="label">Daily average</div>
<div class="value">{money(reports.daily_average(expenses, month))}</div>
<div class="sub">per day this month</div></div>
<div class="card stat"><div class="label">Month-end forecast</div>
<div class="value {fc_class}">{money(forecast)}</div>
<div class="sub">at your current pace</div></div></div>"""


def _legend(breakdown: list[tuple[str, float, float]]) -> str:
    rows = "".join(
        f'<div><span><span class="dot" style="background:'
        f'{CATEGORY_COLORS.get(cat, "#94a3b8")}"></span>{esc(cat)}</span>'
        f'<span><b>{money(amt)}</b> · {pct:.0f}%</span></div>'
        for cat, amt, pct in breakdown
    )
    return f'<div class="legend">{rows}</div>'


def _insights_html(expenses: list[Expense], month: str,
                   budget: float | None) -> str:
    icons = ["🏆", "🧾", "🔮", "💡", "🎉"]
    items = "".join(
        f'<div class="insight"><div class="icon">{icons[i % len(icons)]}</div>'
        f'<div>{esc(text)}</div></div>'
        for i, text in enumerate(reports.smart_insights(expenses, month, budget))
    )
    return f'<div class="card"><h2>✨ Smart insights</h2>{items}</div>'


def _table(expenses: list[Expense]) -> str:
    rows = "".join(
        f'<tr><td>{esc(e.spent_on)}</td><td>{esc(e.title)}</td>'
        f'<td><span class="pill" style="background:'
        f'{CATEGORY_COLORS.get(e.category, "#94a3b8")}">{esc(e.category)}</span></td>'
        f'<td class="amt">{money(e.amount)}</td></tr>'
        for e in expenses
    )
    return (f'<table><tr><th>Date</th><th>Title</th><th>Category</th>'
            f'<th class="amt">Amount</th></tr>{rows}</table>')


def render_page(db: ExpenseDB, page: str = "overview",
                month: str | None = None) -> str:
    """Render one dashboard page as a full HTML string (testable, no server)."""
    month = month or date.today().strftime("%Y-%m")
    expenses = db.list_expenses(month=month, limit=500)
    budget = db.get_budget(month)
    spent = reports.total_spent(expenses)
    status = reports.budget_status(spent, budget)
    breakdown = reports.category_breakdown(expenses)

    if page == "charts":
        bars = "".join(
            f'<div class="bar-row"><div class="name">{esc(cat)}</div>'
            f'<div class="track"><div class="fill" style="width:{pct}%;'
            f'background:{CATEGORY_COLORS.get(cat, "#94a3b8")}"></div></div>'
            f'<div class="amt">{money(amt)} · {pct:.0f}%</div></div>'
            for cat, amt, pct in breakdown
        )
        split = reports.weekend_vs_weekday(expenses)
        body = f"""{_alert_html(status, budget)}
<div class="grid">
<div class="card center"><h2>Spending by category</h2>{donut_svg(breakdown, 260)}
{_legend(breakdown)}</div>
<div class="card"><h2>Category breakdown</h2>{bars}
<h2 style="margin-top:26px">Weekend vs weekday</h2>
<div class="bar-row"><div class="name">Weekdays</div><div class="track">
<div class="fill" style="width:{split['weekday'] / max(split['weekday'], split['weekend'], 1) * 100:.0f}%;background:#38bdf8"></div></div>
<div class="amt">{money(split['weekday'])}</div></div>
<div class="bar-row"><div class="name">Weekends</div><div class="track">
<div class="fill" style="width:{split['weekend'] / max(split['weekday'], split['weekend'], 1) * 100:.0f}%;background:#f472b6"></div></div>
<div class="amt">{money(split['weekend'])}</div></div>
</div></div>
<div class="card mt"><h2>Daily spending</h2>{daily_bars_svg(expenses, month)}</div>"""
        return _layout("Charts", "charts", body, month)

    if page == "expenses":
        options = "".join(f'<option>{c}</option>' for c in CATEGORIES)
        body = f"""{_alert_html(status, budget)}
<div class="card"><h2>➕ Add an expense</h2>
<form class="add" method="post" action="/add">
<input name="title" placeholder="Title — e.g. Chicken biryani" size="34" required>
<input name="amount" type="number" min="1" step="any" placeholder="Amount (Rs)" required>
<select name="category">{options}</select>
<button type="submit">Add expense</button></form></div>
<div class="card mt"><h2>🧾 All expenses — {money(spent)} total</h2>
{_table(expenses)}</div>"""
        return _layout("Expenses", "expenses", body, month)

    if page == "budget":
        forecast = reports.forecast_month_end(expenses, month)
        body = f"""{_alert_html(status, budget)}
<div class="grid">
<div class="card"><h2>Monthly budget</h2><div class="big-ring">
{ring_svg(status['percent'], status['status'])}
<div><div class="stat"><div class="label">Spent</div>
<div class="value">{money(spent)}</div></div>
<div class="stat" style="margin-top:14px"><div class="label">Budget</div>
<div class="value sky">{money(budget) if budget else '—'}</div></div>
<div class="stat" style="margin-top:14px"><div class="label">Remaining</div>
<div class="value {'red' if (status['remaining'] or 0) < 0 else 'green'}">
{money(status['remaining']) if status['remaining'] is not None else '—'}</div></div>
</div></div></div>
<div class="card"><h2>🔮 Forecast &amp; safety check</h2>
<div class="insight"><div class="icon">📈</div><div>At your current pace of
<b>{money(reports.daily_average(expenses, month))}/day</b> you will spend about
<b>{money(forecast)}</b> by month end.</div></div>
<div class="insight"><div class="icon">{'🚨' if budget and forecast > budget else '✅'}</div>
<div>{'That is ' + money(forecast - (budget or 0)) + ' OVER your budget — slow down a little!'
      if budget and forecast > budget else
      'Your forecast is inside your budget. Keep it up!'}</div></div>
<div class="insight"><div class="icon">⚠️</div><div>The tracker warns you at
<b>80%</b> of your budget and alerts you the moment you cross it.</div></div>
<h2 style="margin-top:20px">Set this month's budget</h2>
<form class="add" method="post" action="/budget">
<input name="amount" type="number" min="1" step="any" placeholder="e.g. 30000" required>
<button type="submit">Set budget</button></form></div></div>
<div class="card mt"><h2>Where the budget went</h2>{_legend(breakdown)}</div>"""
        return _layout("Budget", "budget", body, month)

    # overview
    body = f"""{_alert_html(status, budget)}
{_stats_row(expenses, month, budget)}
<div class="grid mt">
<div class="card center"><h2>Spending by category</h2>{donut_svg(breakdown)}
{_legend(breakdown)}</div>
<div class="card center"><h2>Budget progress</h2>
{ring_svg(status['percent'], status['status'])}
<p style="margin-top:12px;color:#94a3b8">{money(spent)} of
{money(budget) if budget else '—'} budget</p></div>
</div>
<div class="grid mt"><div>{_insights_html(expenses, month, budget)}</div>
<div class="card"><h2>🧾 Recent expenses</h2>{_table(expenses[:7])}</div></div>"""
    return _layout("Overview", "overview", body, month)


# --------------------------------------------------------------------- server
def make_handler(db_path: Path | str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):  # keep the terminal clean
            pass

        def _send(self, body: str, content_type: str = "text/html") -> None:
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):  # noqa: N802 (http.server naming)
            path = urlparse(self.path).path
            page = {"/": "overview", "/charts": "charts",
                    "/expenses": "expenses", "/budget": "budget"}.get(path)
            if page is None:
                self.send_error(404)
                return
            db = ExpenseDB(db_path)
            try:
                self._send(render_page(db, page))
            finally:
                db.close()

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", 0))
            form = parse_qs(self.rfile.read(length).decode("utf-8"))
            db = ExpenseDB(db_path)
            try:
                if self.path == "/add":
                    db.add_expense(form["title"][0], float(form["amount"][0]),
                                   form["category"][0])
                    target = "/expenses"
                elif self.path == "/budget":
                    db.set_budget(date.today().strftime("%Y-%m"),
                                  float(form["amount"][0]))
                    target = "/budget"
                else:
                    self.send_error(404)
                    return
            except (KeyError, ValueError) as exc:
                self._send(f"<h1>Invalid input: {esc(exc)}</h1>")
                return
            finally:
                db.close()
            self.send_response(303)
            self.send_header("Location", target)
            self.end_headers()

    return Handler


def serve(db_path: Path | str | None = None, port: int = 8765) -> None:
    """Start the dashboard server (blocks until Ctrl+C)."""
    from database import DEFAULT_DB

    server = ThreadingHTTPServer(("127.0.0.1", port),
                                 make_handler(db_path or DEFAULT_DB))
    print(f"Smart Expense Tracker dashboard: http://127.0.0.1:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped. Allah Hafiz!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Expense Tracker dashboard")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=None)
    args = parser.parse_args()
    serve(args.db, args.port)
