#!/usr/bin/env python3
"""Expense Tracker — a smart personal finance tracker for students.

Built by Muhammad Hamza Amin (BSCS student, Government College University,
Lahore) as a first real Python project.

Run it two ways:
    python3 expense_tracker.py            # interactive menu
    python3 expense_tracker.py summary    # or use commands directly
    python3 expense_tracker.py --help     # see every command

Only the Python standard library is used (sqlite3, argparse, csv), so it
runs anywhere with zero installation.
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

from database import CATEGORIES, ExpenseDB
import reports

# --------------------------------------------------------------- terminal UI
# ANSI colours; automatically disabled when output is piped to a file.
_USE_COLOR = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _USE_COLOR else text


def green(t: str) -> str: return _c("32", t)
def yellow(t: str) -> str: return _c("33", t)
def red(t: str) -> str: return _c("31", t)
def cyan(t: str) -> str: return _c("36", t)
def bold(t: str) -> str: return _c("1", t)


def money(amount: float) -> str:
    return f"Rs {amount:,.0f}"


def current_month() -> str:
    return date.today().strftime("%Y-%m")


def bar(percent: float, width: int = 24) -> str:
    """A small text progress bar, e.g. [########------] 57%"""
    filled = int(round(min(percent, 100) / 100 * width))
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def print_table(headers: list[str], rows: list[list[str]]) -> None:
    """Print a clean aligned table without any external library."""
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    line = "  ".join("-" * w for w in widths)
    print(bold("  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))))
    print(line)
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))


# ------------------------------------------------------------------ commands
def cmd_add(db: ExpenseDB, args: argparse.Namespace) -> None:
    expense_id = db.add_expense(args.title, args.amount, args.category,
                                args.date, args.note or "")
    print(green(f"Added #{expense_id}: {args.title} — {money(args.amount)} "
                f"({args.category})"))
    show_budget_alert(db, (args.date or date.today().isoformat())[:7])


def cmd_list(db: ExpenseDB, args: argparse.Namespace) -> None:
    expenses = db.list_expenses(month=args.month, category=args.category,
                                keyword=args.search)
    if not expenses:
        print(yellow("No expenses found."))
        return
    rows = [[str(e.id), e.spent_on, e.title, e.category, money(e.amount)]
            for e in expenses]
    print_table(["ID", "Date", "Title", "Category", "Amount"], rows)
    print(bold(f"\nTotal: {money(reports.total_spent(expenses))} "
               f"({len(expenses)} expenses)"))


def cmd_delete(db: ExpenseDB, args: argparse.Namespace) -> None:
    if db.delete_expense(args.id):
        print(green(f"Deleted expense #{args.id}."))
    else:
        print(red(f"No expense with ID {args.id}."))


def cmd_budget(db: ExpenseDB, args: argparse.Namespace) -> None:
    month = args.month or current_month()
    if args.amount is not None:
        db.set_budget(month, args.amount)
        print(green(f"Budget for {month} set to {money(args.amount)}."))
    show_budget_alert(db, month, always=True)


def show_budget_alert(db: ExpenseDB, month: str, always: bool = False) -> None:
    """Print the budget bar, and a warning when near or over budget."""
    expenses = db.list_expenses(month=month)
    spent = reports.total_spent(expenses)
    budget = db.get_budget(month)
    status = reports.budget_status(spent, budget)

    if status["status"] == "no-budget":
        if always:
            print(yellow(f"No budget set for {month}. "
                         f"Set one:  python3 expense_tracker.py budget 30000"))
        return

    print(f"\nBudget {month}: {money(spent)} of {money(budget)} "
          f"{bar(status['percent'])} {status['percent']}%")
    if status["status"] == "over":
        print(red(f"OVER BUDGET by {money(-status['remaining'])}! "
                  "Time to pause non-essential spending."))
    elif status["status"] == "warning":
        print(yellow(f"Warning: only {money(status['remaining'])} left "
                     "for the rest of the month."))
    elif always:
        print(green(f"{money(status['remaining'])} remaining. You are on track."))


def cmd_summary(db: ExpenseDB, args: argparse.Namespace) -> None:
    month = args.month or current_month()
    expenses = db.list_expenses(month=month)
    print(bold(cyan(f"\n=== Monthly Summary: {month} ===")))
    if not expenses:
        print(yellow("No expenses recorded this month yet."))
        return

    print(f"Total spent:      {bold(money(reports.total_spent(expenses)))}")
    print(f"Daily average:    {money(reports.daily_average(expenses, month))}")
    print(f"Month-end forecast: {money(reports.forecast_month_end(expenses, month))}")
    show_budget_alert(db, month, always=True)

    print(bold("\nCategory breakdown:"))
    for category, amount, percent in reports.category_breakdown(expenses):
        print(f"  {category:<15} {money(amount):>12}  {bar(percent)} {percent}%")

    print(bold("\nSmart insights:"))
    for insight in reports.smart_insights(expenses, month, db.get_budget(month)):
        print(f"  * {insight}")


def cmd_recurring(db: ExpenseDB, args: argparse.Namespace) -> None:
    if args.title:  # adding a new recurring expense
        rid = db.add_recurring(args.title, args.amount, args.category, args.day)
        print(green(f"Recurring #{rid} saved: {args.title} — "
                    f"{money(args.amount)} on day {args.day} of every month."))
    rows = db.list_recurring()
    if not rows:
        print(yellow("No recurring expenses yet."))
        return
    print_table(
        ["ID", "Title", "Category", "Amount", "Day"],
        [[str(r["id"]), r["title"], r["category"], money(r["amount"]),
          str(r["day"])] for r in rows],
    )


def cmd_export(db: ExpenseDB, args: argparse.Namespace) -> None:
    expenses = db.list_expenses(month=args.month, limit=100000)
    path = Path(args.file)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "date", "title", "category", "amount", "note"])
        for e in expenses:
            writer.writerow([e.id, e.spent_on, e.title, e.category,
                             e.amount, e.note])
    print(green(f"Exported {len(expenses)} expenses to {path}"))


def cmd_dashboard(db: ExpenseDB, args: argparse.Namespace) -> None:
    import dashboard

    db.close()  # the server opens its own connections per request
    dashboard.serve(args.db_path, args.port)


def cmd_demo(db: ExpenseDB, args: argparse.Namespace) -> None:
    if args.clear:
        removed = db.clear_demo()
        print(green(f"Cleared {removed} demo expenses."))
        return
    added = db.seed_demo()
    if added:
        print(green(f"Demo data added: {added} sample expenses for "
                    f"{current_month()} plus a Rs 30,000 budget."))
        print("Try:  python3 expense_tracker.py summary")
        print("Remove it any time:  python3 expense_tracker.py demo --clear")
    else:
        print(yellow("Demo data already exists. "
                     "Clear it first with: demo --clear"))


# -------------------------------------------------------------- interactive
def interactive(db: ExpenseDB) -> None:
    print(bold(cyan("\n=== Expense Tracker ===")))
    print("Track where your money goes, stay inside your budget.")
    while True:
        print("\n1) Add expense      2) List this month   3) Monthly summary")
        print("4) Set budget       5) Search expenses   6) Export to CSV")
        print("7) Load demo data   0) Exit")
        choice = input("Choose an option: ").strip()

        if choice == "0":
            print("Allah Hafiz! Keep tracking.")
            break
        elif choice == "1":
            title = input("Title: ").strip()
            try:
                amount = float(input("Amount (Rs): "))
            except ValueError:
                print(red("Amount must be a number."))
                continue
            print("Categories:", ", ".join(CATEGORIES))
            category = input("Category: ").strip().title() or "Other"
            cmd_add(db, argparse.Namespace(title=title, amount=amount,
                                           category=category, date=None,
                                           note=""))
        elif choice == "2":
            cmd_list(db, argparse.Namespace(month=current_month(),
                                            category=None, search=None))
        elif choice == "3":
            cmd_summary(db, argparse.Namespace(month=None))
        elif choice == "4":
            try:
                amount = float(input("Monthly budget (Rs): "))
            except ValueError:
                print(red("Budget must be a number."))
                continue
            cmd_budget(db, argparse.Namespace(amount=amount, month=None))
        elif choice == "5":
            keyword = input("Search keyword: ").strip()
            cmd_list(db, argparse.Namespace(month=None, category=None,
                                            search=keyword))
        elif choice == "6":
            cmd_export(db, argparse.Namespace(month=None, file="expenses.csv"))
        elif choice == "7":
            cmd_demo(db, argparse.Namespace(clear=False))
        else:
            print(yellow("Please choose a number from the menu."))


# ---------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Expense Tracker — track spending, budgets and insights.")
    parser.add_argument("--db", default=None,
                        help="Path to the SQLite database file")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("add", help="Add an expense")
    p.add_argument("title")
    p.add_argument("amount", type=float)
    p.add_argument("category", choices=CATEGORIES)
    p.add_argument("--date", help="YYYY-MM-DD (default: today)")
    p.add_argument("--note", default="")

    p = sub.add_parser("list", help="List expenses")
    p.add_argument("--month", help="YYYY-MM (default: all)")
    p.add_argument("--category", choices=CATEGORIES)
    p.add_argument("--search", help="Keyword in title/note")

    p = sub.add_parser("delete", help="Delete an expense by ID")
    p.add_argument("id", type=int)

    p = sub.add_parser("budget", help="Set or view the monthly budget")
    p.add_argument("amount", type=float, nargs="?", default=None)
    p.add_argument("--month", help="YYYY-MM (default: current month)")

    p = sub.add_parser("summary", help="Monthly summary with insights")
    p.add_argument("--month", help="YYYY-MM (default: current month)")

    p = sub.add_parser("recurring", help="Add/list recurring monthly expenses")
    p.add_argument("title", nargs="?", default=None)
    p.add_argument("amount", type=float, nargs="?", default=None)
    p.add_argument("category", choices=CATEGORIES, nargs="?", default=None)
    p.add_argument("--day", type=int, default=1,
                   help="Day of month it repeats (1-28)")

    p = sub.add_parser("export", help="Export expenses to CSV")
    p.add_argument("--month", help="YYYY-MM (default: all)")
    p.add_argument("--file", default="expenses.csv")

    p = sub.add_parser("dashboard", help="Open the web dashboard")
    p.add_argument("--port", type=int, default=8765)

    p = sub.add_parser("demo", help="Load or clear demo data")
    p.add_argument("--clear", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.db_path = args.db
    db = ExpenseDB(args.db) if args.db else ExpenseDB()

    # Recurring expenses are applied automatically on every run.
    for title in db.apply_recurring():
        print(cyan(f"Recurring expense added for this month: {title}"))

    commands = {
        "add": cmd_add, "list": cmd_list, "delete": cmd_delete,
        "budget": cmd_budget, "summary": cmd_summary,
        "recurring": cmd_recurring, "export": cmd_export, "demo": cmd_demo,
        "dashboard": cmd_dashboard,
    }
    try:
        if args.command is None:
            interactive(db)
        else:
            commands[args.command](db, args)
    except (ValueError, FileNotFoundError) as exc:
        print(red(f"Error: {exc}"))
        return 1
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
