"""Database layer for the Expense Tracker.

All storage lives in a single SQLite file (created automatically), so the
project needs no pip installs and runs anywhere Python 3 runs.

Tables
------
expenses          one row per expense
budgets           one monthly budget limit per month (YYYY-MM)
recurring         expenses that repeat every month (rent, subscriptions...)
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

DEFAULT_DB = Path(__file__).with_name("expenses.db")

# Categories a student actually spends on. Anything else goes to "Other".
CATEGORIES = [
    "Food",
    "Transport",
    "Education",
    "Shopping",
    "Entertainment",
    "Bills",
    "Health",
    "Other",
]


@dataclass
class Expense:
    """One expense row."""

    id: int
    title: str
    amount: float
    category: str
    spent_on: str  # ISO date, YYYY-MM-DD
    note: str = ""
    is_demo: int = 0


class ExpenseDB:
    """Small wrapper around SQLite with one method per operation."""

    def __init__(self, db_path: Path | str = DEFAULT_DB) -> None:
        self.db_path = str(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    # ------------------------------------------------------------------ setup
    def _create_tables(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                title     TEXT    NOT NULL,
                amount    REAL    NOT NULL CHECK (amount > 0),
                category  TEXT    NOT NULL,
                spent_on  TEXT    NOT NULL,
                note      TEXT    DEFAULT '',
                is_demo   INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS budgets (
                month TEXT PRIMARY KEY,          -- YYYY-MM
                limit_amount REAL NOT NULL CHECK (limit_amount > 0)
            );
            CREATE TABLE IF NOT EXISTS recurring (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                title     TEXT NOT NULL,
                amount    REAL NOT NULL CHECK (amount > 0),
                category  TEXT NOT NULL,
                day       INTEGER NOT NULL CHECK (day BETWEEN 1 AND 28),
                last_applied TEXT DEFAULT ''     -- YYYY-MM last added for
            );
            """
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # --------------------------------------------------------------- expenses
    def add_expense(
        self,
        title: str,
        amount: float,
        category: str,
        spent_on: str | None = None,
        note: str = "",
        is_demo: bool = False,
    ) -> int:
        """Insert an expense and return its new id."""
        if amount <= 0:
            raise ValueError("Amount must be greater than 0.")
        if category not in CATEGORIES:
            category = "Other"
        spent_on = spent_on or date.today().isoformat()
        # Validate the date format early so reports never break later.
        date.fromisoformat(spent_on)
        cur = self.conn.execute(
            "INSERT INTO expenses (title, amount, category, spent_on, note, is_demo)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (title.strip(), round(amount, 2), category, spent_on, note, int(is_demo)),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_expense(self, expense_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def list_expenses(
        self,
        month: str | None = None,
        category: str | None = None,
        keyword: str | None = None,
        limit: int = 100,
    ) -> list[Expense]:
        """List expenses, optionally filtered by month / category / keyword."""
        query = "SELECT * FROM expenses WHERE 1=1"
        params: list[object] = []
        if month:
            query += " AND substr(spent_on, 1, 7) = ?"
            params.append(month)
        if category:
            query += " AND category = ?"
            params.append(category)
        if keyword:
            query += " AND (title LIKE ? OR note LIKE ?)"
            params += [f"%{keyword}%", f"%{keyword}%"]
        query += " ORDER BY spent_on DESC, id DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(query, params).fetchall()
        return [Expense(**dict(row)) for row in rows]

    # ---------------------------------------------------------------- budgets
    def set_budget(self, month: str, limit_amount: float) -> None:
        if limit_amount <= 0:
            raise ValueError("Budget must be greater than 0.")
        self.conn.execute(
            "INSERT INTO budgets (month, limit_amount) VALUES (?, ?)"
            " ON CONFLICT(month) DO UPDATE SET limit_amount = excluded.limit_amount",
            (month, round(limit_amount, 2)),
        )
        self.conn.commit()

    def get_budget(self, month: str) -> float | None:
        row = self.conn.execute(
            "SELECT limit_amount FROM budgets WHERE month = ?", (month,)
        ).fetchone()
        return float(row["limit_amount"]) if row else None

    # -------------------------------------------------------------- recurring
    def add_recurring(self, title: str, amount: float, category: str, day: int) -> int:
        if amount <= 0:
            raise ValueError("Amount must be greater than 0.")
        if not 1 <= day <= 28:
            raise ValueError("Day must be between 1 and 28 (so it exists every month).")
        if category not in CATEGORIES:
            category = "Other"
        cur = self.conn.execute(
            "INSERT INTO recurring (title, amount, category, day) VALUES (?, ?, ?, ?)",
            (title.strip(), round(amount, 2), category, day),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_recurring(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM recurring ORDER BY day").fetchall()

    def apply_recurring(self, today: date | None = None) -> list[str]:
        """Add this month's recurring expenses that are due and not yet added.

        Returns the titles that were added, so the UI can tell the user.
        """
        today = today or date.today()
        month = today.strftime("%Y-%m")
        added: list[str] = []
        for row in self.list_recurring():
            if row["last_applied"] == month or today.day < row["day"]:
                continue
            spent_on = f"{month}-{row['day']:02d}"
            self.add_expense(row["title"], row["amount"], row["category"], spent_on,
                             note="Recurring expense")
            self.conn.execute(
                "UPDATE recurring SET last_applied = ? WHERE id = ?", (month, row["id"])
            )
            added.append(row["title"])
        self.conn.commit()
        return added

    # ------------------------------------------------------------------- demo
    def seed_demo(self) -> int:
        """Insert clearly-labelled demo data for the current month.

        Returns how many demo rows were inserted (0 if demo data already
        exists, so running it twice never duplicates anything).
        """
        existing = self.conn.execute(
            "SELECT COUNT(*) AS n FROM expenses WHERE is_demo = 1"
        ).fetchone()["n"]
        if existing:
            return 0

        today = date.today()
        month = today.strftime("%Y-%m")
        # (day, title, amount, category) — realistic student spending in PKR.
        demo = [
            (1, "Hostel mess fee", 6500, "Food"),
            (1, "Mobile internet package", 850, "Bills"),
            (2, "Bus fare to university", 200, "Transport"),
            (3, "Notebook and pens", 450, "Education"),
            (4, "Chicken biryani with friends", 650, "Food"),
            (5, "Photocopies of notes", 300, "Education"),
            (6, "Rickshaw ride", 350, "Transport"),
            (7, "New earphones", 2200, "Shopping"),
            (8, "Groceries", 1800, "Food"),
            (9, "Online course (Python)", 1500, "Education"),
            (10, "Movie ticket", 800, "Entertainment"),
            (11, "Bus fare to university", 200, "Transport"),
            (12, "Lunch at cafeteria", 550, "Food"),
            (13, "Laundry", 400, "Other"),
            (14, "Chai and snacks", 250, "Food"),
            (15, "Electricity bill share", 1200, "Bills"),
            (16, "T-shirt", 1600, "Shopping"),
            (17, "Medicine", 600, "Health"),
            (18, "Game top-up", 500, "Entertainment"),
            (19, "Bus fare to university", 200, "Transport"),
            (20, "Dinner with family", 2400, "Food"),
        ]
        count = 0
        for day, title, amount, category in demo:
            if day > today.day:  # never create expenses in the future
                continue
            self.add_expense(title, amount, category, f"{month}-{day:02d}",
                             note="Demo data", is_demo=True)
            count += 1
        if self.get_budget(month) is None:
            self.set_budget(month, 30000)
        return count

    def clear_demo(self) -> int:
        """Delete every demo row. Returns how many were removed."""
        cur = self.conn.execute("DELETE FROM expenses WHERE is_demo = 1")
        self.conn.commit()
        return cur.rowcount
