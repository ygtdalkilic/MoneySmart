"""MS-077: the numbers agree with each other.

Two kinds of check, written up in docs/test-results-consistency.md:

1. The demo accounts (alex.demo, priya.demo), with whatever data the local
   database holds: seed-data.sql, or the state scripts/reset_demo.py leaves.
   Each number the API shows is compared with a sum written here by hand in
   SQL, straight from the transactions table. The app's own views
   (budget_progress, savings_goal_progress) are deliberately not used for the
   expected value, or the check would compare a view with itself.

2. What deleting does, on fresh accounts: deleting a goal keeps its
   transactions, deleting a user leaves nothing of theirs behind.

Bills (MS-097) and "Left to spend this month" (MS-103) are not built yet;
their checks are listed in the write-up, to add when they are merged.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.database import SessionLocal

DEMO_EMAILS = ["alex.demo@example.com", "priya.demo@example.com"]
DEMO_PASSWORD = "Password123!"


def money(value):
    return Decimal(str(value))


def sql(query, **params):
    with SessionLocal() as db:
        return db.execute(text(query), params).mappings().all()


def sql_value(query, **params):
    with SessionLocal() as db:
        return db.execute(text(query), params).scalar_one()


@pytest.fixture(params=DEMO_EMAILS, ids=["alex", "priya"])
def demo(request, client):
    email = request.param
    if not sql("SELECT 1 FROM users WHERE email = :email", email=email):
        pytest.skip(f"{email} is not in this database; load seed-data.sql first")
    response = client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200, response.text
    return {
        "id": response.json()["user"]["id"],
        "headers": {"Authorization": f"Bearer {response.json()['access_token']}"},
    }


# --- 1. The demo accounts ---------------------------------------------------

def test_the_demo_account_has_data_to_check(client, demo):
    # Guards the checks below: on an empty account they would all pass.
    assert client.get("/transactions", headers=demo["headers"]).json()
    assert client.get("/budgets", headers=demo["headers"]).json()


def test_every_budgets_spent_is_the_sum_of_its_expenses(client, demo):
    budgets = client.get("/budgets", headers=demo["headers"]).json()

    for b in budgets:
        by_hand = sql_value(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = :user_id
              AND category = :category
              AND type = 'EXPENSE'
              AND occurred_on >= :start AND occurred_on <= :end
            """,
            user_id=demo["id"], category=b["category"],
            start=b["period_start"], end=b["period_end"],
        )
        where = f"{b['category']} {b['month']}"
        assert money(b["spent_amount"]) == by_hand, where
        assert money(b["remaining_amount"]) == money(b["amount"]) - by_hand, where


def test_every_goals_saved_amount_is_the_sum_of_its_contributions(client, demo):
    goals = client.get("/saving-goals", headers=demo["headers"]).json()

    for g in goals:
        by_hand = sql_value(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE savings_goal_id = :goal_id",
            goal_id=g["id"],
        )
        assert money(g["saved_amount"]) == by_hand, g["name"]
        assert money(g["remaining_amount"]) == money(g["target_amount"]) - by_hand, g["name"]


@pytest.mark.parametrize("group_by", ["day", "week", "month"])
def test_report_categories_trend_and_totals_add_up_to_the_same(client, demo, group_by):
    first, last = sql(
        "SELECT MIN(occurred_on) AS first, MAX(occurred_on) AS last "
        "FROM transactions WHERE user_id = :user_id",
        user_id=demo["id"],
    )[0].values()

    report = client.get(
        "/reports",
        headers=demo["headers"],
        params={"start_date": str(first), "end_date": str(last), "group_by": group_by},
    ).json()

    by_hand = sql(
        """
        SELECT
            COALESCE(SUM(amount) FILTER (WHERE type = 'INCOME'), 0)  AS income,
            COALESCE(SUM(amount) FILTER (
                WHERE type = 'EXPENSE' AND category <> 'Savings'), 0) AS spending,
            COALESCE(SUM(amount) FILTER (
                WHERE type = 'EXPENSE' AND category = 'Savings'), 0)  AS saved
        FROM transactions
        WHERE user_id = :user_id
        """,
        user_id=demo["id"],
    )[0]

    for field in ("income", "spending", "saved"):
        totals = money(report["totals"][field])
        assert totals == by_hand[field], f"totals.{field}"
        assert sum(money(c[field]) for c in report["categories"]) == totals, f"categories.{field}"
        assert sum(money(t[field]) for t in report["trend"]) == totals, f"trend.{field}"
    assert money(report["totals"]["net"]) == (
        by_hand["income"] - by_hand["spending"] - by_hand["saved"]
    )


def test_a_months_report_spending_per_category_matches_its_budgets(client, demo):
    # The same question two ways: the budget's "spent" and the report's
    # spending for that category over the budget's month.
    budgets = client.get("/budgets", headers=demo["headers"]).json()

    for month in {b["month"] for b in budgets}:
        in_month = [b for b in budgets if b["month"] == month]
        report = client.get(
            "/reports",
            headers=demo["headers"],
            params={"start_date": in_month[0]["period_start"],
                    "end_date": in_month[0]["period_end"]},
        ).json()
        spending = {c["category"]: money(c["spending"]) for c in report["categories"]}

        for b in in_month:
            assert money(b["spent_amount"]) == spending.get(b["category"], Decimal("0")), (
                f"{b['category']} {month}"
            )


# --- 2. Deleting ------------------------------------------------------------

def test_deleting_a_goal_keeps_its_transactions(client, signed_in):
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Bike", "target_amount": "800.00",
              "target_date": str(date.today().replace(year=date.today().year + 1))},
    ).json()["id"]
    contribution = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "250.00", "category": "Savings",
              "occurred_on": str(date.today()), "savings_goal_id": goal},
    ).json()["id"]

    assert client.delete(f"/saving-goals/{goal}", headers=signed_in).status_code == 204

    kept = client.get(f"/transactions/{contribution}", headers=signed_in)
    assert kept.status_code == 200
    assert kept.json()["savings_goal_id"] is None
    assert money(kept.json()["amount"]) == Decimal("250.00")


def test_deleting_a_user_leaves_nothing_of_theirs(client):
    email = f"test-{uuid.uuid4().hex[:12]}@example.com"
    session = client.post("/auth/register", json={"email": email, "password": "Password123!"}).json()
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    today = date.today()
    goal = client.post("/saving-goals", headers=headers, json={
        "name": "Trip", "target_amount": "500.00",
        "target_date": str(today.replace(year=today.year + 1))}).json()["id"]
    client.post("/budgets", headers=headers, json={
        "category": "Dining", "amount": "100.00", "month": f"{today:%Y-%m}"})
    client.post("/transactions", headers=headers, json={
        "type": "EXPENSE", "amount": "40.00", "category": "Savings",
        "occurred_on": str(today), "savings_goal_id": goal})

    user_id = session["user"]["id"]
    # Every table, not only the ones known today: a table added later that
    # holds user rows but does not go with the user fails here.
    tables = [
        row["table_name"] for row in sql(
            """
            SELECT c.table_name
            FROM information_schema.columns c
            JOIN information_schema.tables t USING (table_schema, table_name)
            WHERE c.table_schema = 'public'
              AND c.column_name = 'user_id'
              AND t.table_type = 'BASE TABLE'
            """
        )
    ]
    assert {"budgets", "savings_goals", "transactions"} <= set(tables)

    with SessionLocal() as db:
        db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
        db.commit()

    left = {
        table: sql_value(f'SELECT COUNT(*) FROM "{table}" WHERE user_id = :id', id=user_id)
        for table in tables
    }
    assert left == {table: 0 for table in tables}
