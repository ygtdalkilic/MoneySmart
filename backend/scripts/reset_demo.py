"""MS-048: put the demo accounts back to a known state before a demo.

    cd backend
    python scripts/reset_demo.py

What it does
------------
Deletes everything belonging to the two demo accounts and writes a fresh set of
transactions, budgets and saving goals, dated relative to today. Nobody else's
rows are touched, and no table is dropped.

Why the dates are relative
--------------------------
docs/database/seed-data.sql has fixed dates (July-September 2026). Loading it
before a demo in any later month leaves the dashboard empty, the spending
summary unavailable and the budget warnings list empty, because every one of
those asks about *this* month. This script builds the same situations around
whatever today is, so the demo always has:

    Dining      85% of its limit        -> WARNING  (MS-032/MS-033)
    Transport   110% of its limit       -> EXCEEDED
    Groceries   50% of its limit        -> OK
    Entertainment  nothing spent        -> OK, and not in the warnings list
    two earlier months of history       -> the summary and estimate have
                                           something to compare against
    a saving goal in each of 4 states
    bills: Netflix overdue by 2 days, Gym due in 3 days, Phone plan and
           Rent (autopay) further out                     (MS-097)

Safety
------
Two separate guards, because a mistake here would destroy the team's data:

  1. It reads DEMO_DATABASE_URL, not DATABASE_URL. Pointing the demo reset at
     the shared production branch therefore takes a deliberate act, not a
     forgotten environment variable.
  2. It refuses to run when DEMO_DATABASE_URL matches the DATABASE_URL in
     backend/.env, which is the production branch for most of the team.

On top of that, every statement is scoped to the two demo user ids, so even a
reset aimed at the wrong database can only affect the demo accounts.

Set DEMO_DATABASE_URL to the Neon **Dev** branch's connection string:

    export DEMO_DATABASE_URL="postgresql://...dev-branch.../neondb?sslmode=require"
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Run as `python scripts/reset_demo.py` from backend/, so `app` is importable.
sys.path.insert(0, str(BACKEND_DIR))

from app.config import normalize_database_url  # noqa: E402

# Matches docs/database/seed-data.sql, so the demo accounts are the same two
# everywhere and README's "Demo accounts" line stays true.
ALEX = "11111111-1111-4111-8111-111111111111"
PRIYA = "22222222-2222-4222-8222-222222222222"
DEMO_USER_IDS = (ALEX, PRIYA)

DEMO_PASSWORD = "Password123!"
# bcrypt hash of DEMO_PASSWORD. Demo data only; never reuse it anywhere real.
DEMO_PASSWORD_HASH = "$2b$12$.4eE9MQZerS7eYKmifvE8eyr9/yN9Vj14216LsyWCL4LNf1TLkemC"


def fail(message: str) -> None:
    print(f"\nRefusing to run: {message}\n", file=sys.stderr)
    raise SystemExit(1)


def demo_database_url() -> str:
    """The Dev branch to reset, after both safety checks."""
    url = os.environ.get("DEMO_DATABASE_URL", "").strip()

    if not url:
        fail(
            "DEMO_DATABASE_URL is not set.\n"
            "  Set it to the Neon 'Dev' branch connection string, for example:\n"
            '    export DEMO_DATABASE_URL="postgresql://...dev.../neondb?sslmode=require"\n'
            "  It is deliberately a different variable from DATABASE_URL so the\n"
            "  demo reset can never run against production by accident."
        )

    # dotenv_values reads the file without touching os.environ, so this check
    # cannot be defeated by whatever is already exported in the shell.
    configured = dotenv_values(BACKEND_DIR / ".env").get("DATABASE_URL", "")
    if configured and url.strip() == configured.strip():
        fail(
            "DEMO_DATABASE_URL is the same database as DATABASE_URL in backend/.env.\n"
            "  That is the branch the team develops against. Use the Neon 'Dev'\n"
            "  branch for demo resets instead (Neon Console -> Branches)."
        )

    return url


def _month_start(day: date, months_back: int = 0) -> date:
    index = day.year * 12 + (day.month - 1) - months_back
    return date(index // 12, index % 12 + 1, 1)


def _month_end(first: date) -> date:
    return _month_start(first, -1) - timedelta(days=1)


def build_demo_data(today: date) -> dict:
    """Every row the demo needs, positioned around `today`.

    Spending is dated on the 2nd of its month, or today when today is earlier
    than that, so a reset run on the 1st still has this month's expenses in
    the past rather than in the future (the API rejects future dates).
    """
    this_month = _month_start(today)
    last_month = _month_start(today, 1)
    two_months_ago = _month_start(today, 2)
    # The estimate averages the three full months before this one, so the demo
    # carries three. With fewer, it still answers but says so in its wording.
    three_months_ago = _month_start(today, 3)

    def day_in(month: date, day: int) -> date:
        wanted = min(month.replace(day=day), _month_end(month))
        # Never later than today: the demo must not contain future spending.
        return min(wanted, today) if month == this_month else wanted

    # Budgets cover the whole of this month, so they are "current" today.
    budgets = [
        # category, limit, threshold, note
        ("Dining", "200.00", 80, "Eating out and coffee"),
        ("Transport", "150.00", 80, "Transit pass and rideshare"),
        ("Groceries", "400.00", 80, None),
        ("Entertainment", "100.00", 80, "Nothing spent yet this month"),
    ]

    # This month's expenses, chosen to land on the statuses the demo shows:
    #   Dining      170 / 200 = 85%   WARNING
    #   Transport   165 / 150 = 110%  EXCEEDED
    #   Groceries   200 / 400 = 50%   OK
    #   Entertainment 0 / 100 = 0%    OK
    this_month_expenses = [
        ("Dining", "62.00", day_in(this_month, 2), "Dinner with friends"),
        ("Dining", "58.00", day_in(this_month, 6), "Team lunch"),
        ("Dining", "50.00", day_in(this_month, 11), "Weekend brunch"),
        ("Transport", "120.00", day_in(this_month, 2), "Monthly transit pass"),
        ("Transport", "45.00", day_in(this_month, 9), "Rideshare home"),
        ("Groceries", "110.00", day_in(this_month, 3), "Weekly shop"),
        ("Groceries", "90.00", day_in(this_month, 10), "Weekly shop"),
        ("Rent", "1200.00", day_in(this_month, 1), "No budget set for rent"),
        ("Utilities", "95.00", day_in(this_month, 4), None),
    ]

    # Three earlier months, so the summary has a previous month to state and
    # the estimate has its full window to average. The Dining spike in the
    # most recent of them is kept from the original seed data, because the
    # estimate's "sudden jump" wording is worth showing.
    history = [
        ("Dining", "105.00", day_in(three_months_ago, 6), None),
        ("Groceries", "298.00", day_in(three_months_ago, 4), None),
        ("Transport", "135.00", day_in(three_months_ago, 2), None),
        ("Utilities", "91.00", day_in(three_months_ago, 11), None),
        ("Rent", "1200.00", day_in(three_months_ago, 1), None),
        ("Dining", "98.00", day_in(two_months_ago, 8), None),
        ("Groceries", "320.00", day_in(two_months_ago, 5), None),
        ("Transport", "140.00", day_in(two_months_ago, 3), None),
        ("Rent", "1200.00", day_in(two_months_ago, 1), None),
        ("Dining", "237.00", day_in(last_month, 7), "A heavier month for eating out"),
        ("Groceries", "355.00", day_in(last_month, 4), None),
        ("Transport", "150.00", day_in(last_month, 2), None),
        ("Utilities", "88.00", day_in(last_month, 12), None),
        ("Rent", "1200.00", day_in(last_month, 1), None),
    ]

    income = [
        ("Salary", "3200.00", day_in(three_months_ago, 1)),
        ("Salary", "3200.00", day_in(two_months_ago, 1)),
        ("Salary", "3200.00", day_in(last_month, 1)),
        ("Salary", "3200.00", day_in(this_month, 1)),
        ("Freelance", "450.00", day_in(last_month, 18)),
    ]

    # One goal in each status, so every state a screen can render is present.
    goals = [
        {
            "id": "a1111111-0000-4000-8000-000000000001",
            "name": "Emergency Fund",
            "target_amount": "5000.00",
            "target_date": _month_start(today, -9),
            "status": "ACTIVE",
            "note": "Three months of expenses",
            "contributions": [
                ("750.00", day_in(three_months_ago, 15)),
                ("750.00", day_in(last_month, 15)),
            ],
        },
        {
            "id": "a1111111-0000-4000-8000-000000000002",
            "name": "New Laptop",
            "target_amount": "1800.00",
            "target_date": _month_start(today, -2),
            "status": "ACHIEVED",
            "note": "Reached the target",
            "contributions": [("1800.00", day_in(two_months_ago, 20))],
        },
        {
            "id": "a1111111-0000-4000-8000-000000000003",
            "name": "Vacation",
            "target_amount": "3000.00",
            "target_date": _month_start(today, -14),
            "status": "PAUSED",
            "note": "On hold until the laptop is paid off",
            "contributions": [("400.00", day_in(two_months_ago, 22))],
        },
        {
            "id": "a1111111-0000-4000-8000-000000000004",
            "name": "Car Down Payment",
            "target_amount": "6000.00",
            "target_date": _month_start(today, -18),
            "status": "CANCELLED",
            "note": "Decided against it for now",
            "contributions": [],
        },
    ]

    # Bills, dated from today so the Bills page always has an overdue one, a
    # due-soon one and upcoming ones. All remind 3 days ahead, the default.
    #   name, amount, category, next due on, autopay
    bills = [
        ("Rent", "1200.00", "Rent", _month_start(today, -1), True),
        ("Phone plan", "55.00", "Utilities", today + timedelta(days=12), False),
        ("Netflix", "16.99", "Entertainment", today - timedelta(days=2), False),
        ("Gym", "45.00", "Health", today + timedelta(days=3), False),
    ]

    # Priya exists to show that one account never sees another's data. Her
    # rows are deliberately few and different. Her goal deliberately reuses
    # Alex's name: goal names are unique per user, not globally, and
    # tests/test_auth.py relies on her owning a goal Alex must not be able to
    # read, edit or delete.
    priya = {
        "budgets": [("Groceries", "250.00", 80, None)],
        "expenses": [
            ("Groceries", "40.00", day_in(this_month, 3), None),
            ("Dining", "25.00", day_in(this_month, 5), None),
        ],
        "income": [("Salary", "2400.00", day_in(this_month, 1))],
        "goals": [
            {
                "id": "b2222222-0000-4000-8000-000000000001",
                "name": "Emergency Fund",
                "target_amount": "2000.00",
                "target_date": _month_start(today, -6),
                "status": "ACTIVE",
                "note": "Same goal name as Alex's, which must be allowed",
                "contributions": [("300.00", day_in(this_month, 4))],
            },
        ],
    }

    return {
        "this_month": this_month,
        "budgets": budgets,
        "expenses": this_month_expenses + history,
        "income": income,
        "goals": goals,
        "bills": bills,
        "priya": priya,
    }


def reset(connection, today: date) -> dict:
    data = build_demo_data(today)
    this_month = data["this_month"]
    period_start, period_end = this_month, _month_end(this_month)

    # Children before parents. Scoped to the demo users, so nothing else in
    # the database can be affected even if this is pointed somewhere wrong.
    for table in ("bills", "transactions", "savings_goals", "budgets"):
        connection.execute(
            text(f"DELETE FROM {table} WHERE user_id = ANY(:ids)"),
            {"ids": list(DEMO_USER_IDS)},
        )

    # The accounts themselves are written last-known-good rather than deleted,
    # so their ids stay stable and anyone already signed in stays signed in.
    for user_id, email, name in [
        (ALEX, "alex.demo@example.com", "Alex Demo"),
        (PRIYA, "priya.demo@example.com", "Priya Demo"),
    ]:
        connection.execute(
            text("""
                INSERT INTO users (id, email, password_hash, display_name)
                VALUES (:id, :email, :password_hash, :display_name)
                ON CONFLICT (id) DO UPDATE
                SET email         = EXCLUDED.email,
                    password_hash = EXCLUDED.password_hash,
                    display_name  = EXCLUDED.display_name
            """),
            {
                "id": user_id,
                "email": email,
                "password_hash": DEMO_PASSWORD_HASH,
                "display_name": name,
            },
        )

    counts = {"budgets": 0, "goals": 0, "transactions": 0, "bills": 0}

    def add_budget(user_id, category, amount, threshold, note):
        connection.execute(
            text("""
                INSERT INTO budgets
                    (user_id, category, amount, period_start, period_end,
                     alert_threshold_percent, note)
                VALUES
                    (:user_id, :category, :amount, :period_start, :period_end,
                     :threshold, :note)
            """),
            {
                "user_id": user_id,
                "category": category,
                "amount": amount,
                "period_start": period_start,
                "period_end": period_end,
                "threshold": threshold,
                "note": note,
            },
        )
        counts["budgets"] += 1

    def add_transaction(user_id, kind, category, amount, occurred_on,
                        note=None, goal_id=None):
        connection.execute(
            text("""
                INSERT INTO transactions
                    (user_id, type, amount, category, occurred_on, note,
                     savings_goal_id)
                VALUES
                    (:user_id, :type, :amount, :category, :occurred_on, :note,
                     :goal_id)
            """),
            {
                "user_id": user_id,
                "type": kind,
                "amount": amount,
                "category": category,
                "occurred_on": occurred_on,
                "note": note,
                "goal_id": goal_id,
            },
        )
        counts["transactions"] += 1

    for category, amount, threshold, note in data["budgets"]:
        add_budget(ALEX, category, amount, threshold, note)

    def add_goal(user_id, goal):
        connection.execute(
            text("""
                INSERT INTO savings_goals
                    (id, user_id, name, target_amount, target_date, status,
                     note, achieved_at)
                VALUES
                    (:id, :user_id, :name, :target_amount, :target_date,
                     :status, :note, :achieved_at)
            """),
            {
                "id": goal["id"],
                "user_id": user_id,
                "name": goal["name"],
                "target_amount": goal["target_amount"],
                "target_date": goal["target_date"],
                "status": goal["status"],
                "note": goal["note"],
                # The schema insists an ACHIEVED goal has a timestamp, and
                # that no other status has one.
                "achieved_at": today if goal["status"] == "ACHIEVED" else None,
            },
        )
        counts["goals"] += 1

        # Money put toward a goal is a transaction linked to it; that link is
        # what savings_goal_progress sums into the goal's progress.
        for amount, occurred_on in goal["contributions"]:
            add_transaction(
                user_id, "EXPENSE", "Savings", amount, occurred_on,
                note=f"Put toward {goal['name']}", goal_id=goal["id"],
            )

    for goal in data["goals"]:
        add_goal(ALEX, goal)

    for category, amount, occurred_on, note in data["expenses"]:
        add_transaction(ALEX, "EXPENSE", category, amount, occurred_on, note)

    for category, amount, occurred_on in data["income"]:
        add_transaction(ALEX, "INCOME", category, amount, occurred_on)

    for name, amount, category, next_due_on, autopay in data["bills"]:
        connection.execute(
            text("""
                INSERT INTO bills
                    (user_id, name, type, amount, category, frequency,
                     next_due_on, autopay)
                VALUES
                    (:user_id, :name, 'EXPENSE', :amount, :category, 'MONTHLY',
                     :next_due_on, :autopay)
            """),
            {
                "user_id": ALEX,
                "name": name,
                "amount": amount,
                "category": category,
                "next_due_on": next_due_on,
                "autopay": autopay,
            },
        )
        counts["bills"] += 1

    for category, amount, threshold, note in data["priya"]["budgets"]:
        add_budget(PRIYA, category, amount, threshold, note)
    for goal in data["priya"]["goals"]:
        add_goal(PRIYA, goal)
    for category, amount, occurred_on, note in data["priya"]["expenses"]:
        add_transaction(PRIYA, "EXPENSE", category, amount, occurred_on, note)
    for category, amount, occurred_on in data["priya"]["income"]:
        add_transaction(PRIYA, "INCOME", category, amount, occurred_on)

    return counts


def report(connection) -> None:
    """Prints what a demo will actually show, so a bad reset is obvious here
    rather than on the screen in front of the class."""
    rows = connection.execute(
        text("""
            SELECT b.category,
                   b.amount,
                   p.spent_amount,
                   ROUND(p.spent_percent, 1) AS percent,
                   CASE
                       WHEN p.spent_amount >= b.amount THEN 'EXCEEDED'
                       WHEN p.spent_amount * 100
                            >= b.amount * b.alert_threshold_percent THEN 'WARNING'
                       ELSE 'OK'
                   END AS alert_status
            FROM budgets b
            JOIN budget_progress p ON p.budget_id = b.id
            WHERE b.user_id = :user_id
            ORDER BY p.spent_percent DESC
        """),
        {"user_id": ALEX},
    ).mappings().all()

    print("\n  Alex's budgets this month:")
    for row in rows:
        print(
            f"    {row['category']:<14} "
            f"${row['spent_amount']:>8} / ${row['amount']:<9} "
            f"{row['percent']:>6}%  {row['alert_status']}"
        )


def main() -> None:
    url = demo_database_url()
    host = make_url(url).render_as_string(hide_password=True)
    today = date.today()

    print(f"Resetting the demo accounts on:\n  {host}")

    engine = create_engine(normalize_database_url(url), pool_pre_ping=True)
    try:
        # One transaction: either the whole demo set lands, or nothing does,
        # so a failure half way cannot leave a half-built demo.
        with engine.begin() as connection:
            counts = reset(connection, today)
            report(connection)
    except SQLAlchemyError as exc:
        fail(f"the database refused the reset.\n  {exc}")
    finally:
        engine.dispose()

    print(
        f"\n  Wrote {counts['transactions']} transactions, "
        f"{counts['budgets']} budgets, {counts['goals']} saving goals, "
        f"{counts['bills']} bills."
    )
    print(
        "\nDemo sign-in:\n"
        f"  alex.demo@example.com   {DEMO_PASSWORD}   (the full demo)\n"
        f"  priya.demo@example.com  {DEMO_PASSWORD}   (the second user)\n"
    )


if __name__ == "__main__":
    main()
