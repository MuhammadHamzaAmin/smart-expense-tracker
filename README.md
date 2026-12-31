# Expense Tracker — Smart Personal Finance for Students

A command-line expense tracker built in Python by **Muhammad Hamza Amin**,
BSCS student at Government College University, Lahore. It helps students
see where their money goes, stay inside a monthly budget, and get simple
"smart insights" about their spending habits.

> This is my first complete Python project. I built it to practise real
> software skills — databases, clean code structure, and testing — on a
> problem every student actually has.

## Screenshots

**Web dashboard — overview with budget warning, donut chart and smart insights**

![Dashboard overview](screenshots/dashboard-overview.png)

**Charts — category donut, daily spending bars, weekend vs weekday**

![Dashboard charts](screenshots/dashboard-charts.png)

**Budget page — progress ring and month-end forecast**

![Dashboard budget](screenshots/dashboard-budget.png)

**Expenses page — add-expense form and full table**

![Dashboard expenses](screenshots/dashboard-expenses.png)

**Live terminal run**

![Terminal live run](screenshots/terminal-live-run.png)

🎬 **Demo video:** `expense-tracker-demo.mp4` (46 seconds, 1080p) — dashboard
tour, adding an expense, the budget alert firing, and the live terminal run.

## Features

- **Add / list / delete expenses** with title, amount, category, date and note
- **Student-friendly categories** — Food, Transport, Education, Shopping,
  Entertainment, Bills, Health, Other
- **Monthly budget with alerts** — a progress bar shows how much of the
  budget is used; you get a warning at 80% and a clear alert when over budget
- **Monthly summary** — total spent, daily average, and a **month-end
  forecast** ("at this pace you will spend Rs X by month end")
- **Category breakdown** with percentage bars
- **Smart insights** — biggest category, largest expense, weekend vs weekday
  spending, and whether your forecast fits your budget
- **Recurring expenses** — rent, internet package, subscriptions are added
  automatically every month on the day you choose
- **Search & filter** by keyword, category, or month
- **CSV export** so data can be opened in Excel / Google Sheets
- **Demo data** to explore the app instantly, clearly labelled and removable
  with one command
- **Web dashboard** — a polished dark-theme UI with a category donut chart,
  daily-spending bar chart, budget progress ring, smart-insight cards and
  working add-expense / set-budget forms, served by Python's built-in
  `http.server` with hand-generated SVG charts (still zero installs, fully
  offline)
- **Interactive menu mode** for beginners, plus direct commands for speed
- **Zero installation** — only the Python standard library (`sqlite3`,
  `argparse`, `csv`); data is stored in a local SQLite database

## How to Run

Requires Python 3.10+. No pip installs needed.

```bash
# Web dashboard (then open http://127.0.0.1:8765 in your browser)
python3 expense_tracker.py dashboard

# Interactive menu
python3 expense_tracker.py

# Or use commands directly
python3 expense_tracker.py demo                      # load sample data
python3 expense_tracker.py summary                   # monthly summary + insights
python3 expense_tracker.py add "Biryani" 650 Food    # add an expense
python3 expense_tracker.py list --month 2026-12      # list a month
python3 expense_tracker.py list --search chai        # search
python3 expense_tracker.py budget 30000              # set monthly budget
python3 expense_tracker.py recurring "Internet package" 850 Bills --day 1
python3 expense_tracker.py export                    # save expenses.csv
python3 expense_tracker.py demo --clear              # remove demo data
python3 expense_tracker.py --help                    # all commands
```

## Project Structure

```
expense-tracker/
├── expense_tracker.py   # CLI + interactive menu (the user interface)
├── dashboard.py         # web dashboard (http.server + inline SVG charts)
├── database.py          # SQLite storage: expenses, budgets, recurring
├── reports.py           # calculations: totals, breakdown, forecast, insights
├── tests/
│   ├── test_expense_tracker.py   # CLI/database/report tests
│   └── test_dashboard.py         # dashboard rendering tests
├── screenshots/         # app screenshots for this README
└── make_screenshots.py  # optional helper that renders the screenshots
```

The code is split into three layers on purpose: the **interface**
(`expense_tracker.py`) never talks to SQL directly, the **database**
(`database.py`) only stores and retrieves data, and **reports.py** only does
calculations — which makes every part easy to test and explain.

## Run the Tests

```bash
python3 -m unittest discover -s tests -v
```

18 tests cover adding/deleting expenses, totals, category breakdown,
budget warning levels, recurring expenses (added once per month, never
duplicated), search, demo data, the month-end forecast, and dashboard
page rendering (including HTML escaping).

## Tech Used

- **Python 3** — standard library only
- **SQLite** (`sqlite3`) for persistent storage
- **argparse** for the command-line interface
- **unittest** for automated tests
- ANSI colours and text tables/bars for a clean terminal UI

## What I Learned

- How to design a small database schema (expenses, budgets, recurring) and
  write safe SQL with parameterised queries
- How to structure a project into modules instead of one big file, and why
  that makes code easier to test and explain
- Writing unit tests first for tricky logic, like "recurring expenses must
  be added exactly once per month"
- Turning raw data into something useful — forecasts and insights, not just
  a list of numbers
- Handling real-world edge cases: invalid amounts, unknown categories,
  future dates in demo data, and months with different lengths

## Future Improvements

- User accounts and a hosted version
- Edit an existing expense
- Multiple wallets/accounts (cash, bank, JazzCash/Easypaisa)
- Export a monthly PDF report

---

Built by Muhammad Hamza Amin · BSCS, Government College University, Lahore ·
Aspiring Software Engineer · C++ | Python | Problem Solving
