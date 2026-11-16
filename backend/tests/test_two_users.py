"""MS-046: two users, side by side. Alex must never see or change Priya's data.

Priya gets one of each: a transaction, a budget that is 90% used, a savings
goal, a contribution to that goal, and an overdue bill. Alex is a brand-new account with
nothing of his own. Then every feature below is checked from Alex's side:

  - transactions, budgets, saving goals, bills: not in his list; reading, editing or
    deleting Priya's by id answers 404, and her row in the database stays
    exactly as it was
  - budget warnings: Priya's nearly-used-up budget never shows up
  - alerts: none of Priya's alerts (budget, overdue bill) show up for Alex
  - bills: Alex cannot pay or skip Priya's bill, and cannot link his own
    bill to Priya's saving goal
  - spending summary: Alex sees $0 even though Priya has spent money
  - next-month estimate: Alex gets "not available", not Priya's categories
  - CSV export: none of Priya's rows are in Alex's file
  - sending a user_id in the request body: ignored, the row is still Alex's
  - /auth/me: always the signed-in user

The dashboard has no backend route of its own. It is built from the list
routes, the warnings route and the summary route above, so checking those
checks the dashboard.

Importing with Priya's goal name is refused: see test_import.py.

A feature added later (bills, reports, alerts, ...) fails the last test in this
file until it has two-user tests here too (MS-063).

Each user is a fresh account, not a seeded one, so a change to
seed-data.sql cannot break these tests.
"""

import csv
import io
from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.database import SessionLocal
from app.main import app

TODAY = date.today()

# Kind of row -> (database table, API path). Fixed names, never user input,
# so using them in the SQL below is safe.
ROWS = {
    "transaction": ("transactions", "/transactions"),
    "budget": ("budgets", "/budgets"),
    "saving_goal": ("savings_goals", "/saving-goals"),
    "bill": ("bills", "/bills"),
}


@pytest.fixture
def alex(signed_in):
    return signed_in


@pytest.fixture
def priya(client, second_user):
    """Priya's account, plus the ids of what she created."""
    def post(path, body):
        response = client.post(path, headers=second_user, json=body)
        assert response.status_code == 201, response.text
        return response.json()

    goal = post("/saving-goals", {
        "name": "Priya laptop",
        "target_amount": "1000.00",
        "target_date": str(TODAY.replace(year=TODAY.year + 1)),
    })
    budget = post("/budgets", {
        "category": "Dining",
        "amount": "100.00",
        "month": f"{TODAY.year:04d}-{TODAY.month:02d}",
    })
    # $90 of a $100 budget: 90% used, so it is a WARNING for Priya.
    transaction = post("/transactions", {
        "type": "EXPENSE",
        "amount": "90.00",
        "category": "Dining",
        "occurred_on": str(TODAY),
        "note": "priya-dinner",
    })
    # A contribution is an EXPENSE linked to the goal.
    post("/transactions", {
        "type": "EXPENSE",
        "amount": "25.00",
        "category": "Savings",
        "occurred_on": str(TODAY),
        "note": "priya-contribution",
        "savings_goal_id": goal["id"],
    })

    # Overdue, so it is in her ?status=overdue list.
    bill = post("/bills", {
        "name": "Priya phone",
        "amount": "40.00",
        "category": "Utilities",
        "frequency": "MONTHLY",
        "next_due_on": str(TODAY - timedelta(days=2)),
    })

    return {
        "headers": second_user,
        "ids": {
            "transaction": transaction["id"],
            "budget": budget["id"],
            "saving_goal": goal["id"],
            "bill": bill["id"],
        },
    }


def stored_row(table, row_id):
    """The row exactly as the database holds it now, or None if it is gone."""
    with SessionLocal() as db:
        row = db.execute(
            text(f"SELECT * FROM {table} WHERE id = :row_id"),
            {"row_id": row_id},
        ).mappings().first()

    return dict(row) if row else None


# --- Rows: list, read, edit, delete ---------------------------------------

@pytest.mark.parametrize("kind", ROWS)
def test_alex_does_not_see_priyas_rows_in_his_list(client, alex, priya, kind):
    _, path = ROWS[kind]

    response = client.get(path, headers=alex)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("kind", ROWS)
def test_alex_cannot_read_priyas_row_by_id(client, alex, priya, kind):
    _, path = ROWS[kind]

    response = client.get(f"{path}/{priya['ids'][kind]}", headers=alex)

    assert response.status_code == 404


@pytest.mark.parametrize("kind", ROWS)
def test_alex_cannot_edit_priyas_row(client, alex, priya, kind):
    table, path = ROWS[kind]
    row_id = priya["ids"][kind]
    before = stored_row(table, row_id)

    response = client.patch(
        f"{path}/{row_id}",
        headers=alex,
        json={"note": "changed by Alex"},
    )

    assert response.status_code == 404
    assert stored_row(table, row_id) == before


@pytest.mark.parametrize("kind", ROWS)
def test_alex_cannot_delete_priyas_row(client, alex, priya, kind):
    table, path = ROWS[kind]
    row_id = priya["ids"][kind]
    before = stored_row(table, row_id)

    response = client.delete(f"{path}/{row_id}", headers=alex)

    assert response.status_code == 404
    assert stored_row(table, row_id) == before


# --- Bills: pay, skip, and links to a goal ---------------------------------

@pytest.mark.parametrize("action", ["pay", "skip"])
def test_alex_cannot_pay_or_skip_priyas_bill(client, alex, priya, action):
    bill_id = priya["ids"]["bill"]
    before = stored_row("bills", bill_id)

    response = client.post(f"/bills/{bill_id}/{action}", headers=alex)

    assert response.status_code == 404
    assert stored_row("bills", bill_id) == before
    # No transaction was recorded for anyone: not for Alex, not for Priya.
    assert client.get("/transactions", headers=alex).json() == []
    assert len(client.get("/transactions", headers=priya["headers"]).json()) == 2


def test_priyas_overdue_bill_is_not_in_alexs_overdue_list(client, alex, priya):
    hers = client.get("/bills?status=overdue", headers=priya["headers"]).json()
    assert [b["name"] for b in hers] == ["Priya phone"]

    assert client.get("/bills?status=overdue", headers=alex).json() == []


def test_alex_cannot_link_his_bill_to_priyas_goal(client, alex, priya):
    response = client.post("/bills", headers=alex, json={
        "name": "Sneaky",
        "amount": "10.00",
        "category": "Savings",
        "frequency": "MONTHLY",
        "next_due_on": str(TODAY),
        "savings_goal_id": priya["ids"]["saving_goal"],
    })

    assert response.status_code == 404
    assert client.get("/bills", headers=alex).json() == []


# --- Views and files built from Priya's data ------------------------------

def test_priyas_nearly_used_up_budget_is_not_in_alexs_warnings(client, alex, priya):
    # Sanity check first: it really is a warning for Priya, so an empty list
    # for Alex means something.
    hers = client.get("/budgets/warnings", headers=priya["headers"]).json()
    assert [w["category"] for w in hers] == ["Dining"]

    assert client.get("/budgets/warnings", headers=alex).json() == []


def test_copying_last_months_budgets_never_copies_priyas(client, alex, priya):
    # MS-105. Priya has a budget in last month and in this month; Alex has
    # none. His copy must find nothing to copy, and must not touch hers.
    last_month = (TODAY.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    client.post(
        "/budgets",
        headers=priya["headers"],
        json={"category": "Groceries", "amount": "300.00", "month": last_month},
    )
    hers_before = client.get("/budgets", headers=priya["headers"]).json()

    response = client.post("/budgets/copy", headers=alex, json={})

    assert response.status_code == 200
    assert response.json()["created"] == []
    assert response.json()["skipped"] == []
    assert client.get("/budgets", headers=alex).json() == []
    assert client.get("/budgets", headers=priya["headers"]).json() == hers_before


def test_priyas_alerts_are_not_alexs(client, alex, priya):
    # Sanity check first: Priya really has alerts, so an empty list for Alex
    # means something.
    hers = client.get("/alerts", headers=priya["headers"]).json()
    assert {"BUDGET_NEAR", "BILL_OVERDUE"} <= {a["kind"] for a in hers}

    assert client.get("/alerts", headers=alex).json() == []


def test_alexs_spending_summary_does_not_count_priyas_spending(client, alex, priya):
    hers = client.get("/spending-summary", headers=priya["headers"]).json()
    assert hers["current_month"] > 0

    his = client.get("/spending-summary", headers=alex).json()

    assert his["current_month"] == 0
    assert his["available"] is False



def test_alexs_estimate_does_not_use_priyas_history(client, alex, priya):
    last_month = date(TODAY.year - (TODAY.month == 1), TODAY.month - 1 or 12, 10)
    client.post(
        "/transactions",
        headers=priya["headers"],
        json={"type": "EXPENSE", "amount": "70.00", "category": "Dining",
              "occurred_on": str(last_month)},
    )
    hers = client.get("/spending-summary/estimate", headers=priya["headers"]).json()
    assert [c["category"] for c in hers["categories"]] == ["Dining"]

    his = client.get("/spending-summary/estimate", headers=alex).json()

    assert his == {"available": False, "months": [], "categories": []}


def test_alexs_report_counts_none_of_priyas_money(client, alex, priya):
    # MS-063: the reports API (MS-099) answers by category and over time.
    week = {"start_date": str(TODAY - timedelta(days=7)), "end_date": str(TODAY)}
    hers = client.get("/reports", headers=priya["headers"], params=week).json()
    assert hers["categories"], "sanity check: Priya's spending is in her report"

    for group_by in ("day", "week", "month"):
        his = client.get("/reports", headers=alex, params={**week, "group_by": group_by})

        assert his.status_code == 200
        body = his.json()
        assert body["categories"] == []
        assert body["trend"] == []
        assert all(body["totals"][field] == 0 for field in ("income", "spending", "net"))


def test_alexs_export_has_none_of_priyas_rows(client, alex, priya):
    hers = client.get("/transactions/export", headers=priya["headers"])
    assert "priya-dinner" in hers.content.decode("utf-8-sig")

    his = client.get("/transactions/export", headers=alex)
    rows = list(csv.reader(io.StringIO(his.content.decode("utf-8-sig"))))

    assert his.status_code == 200
    assert len(rows) == 1  # only the header row
    assert "priya" not in his.text


# --- Things Alex sends -----------------------------------------------------

def test_a_user_id_in_the_request_body_is_ignored(client, alex, priya):
    me = client.get("/auth/me", headers=alex).json()
    priyas_id = client.get("/auth/me", headers=priya["headers"]).json()["id"]

    created = client.post(
        "/transactions",
        headers=alex,
        json={
            "type": "EXPENSE",
            "amount": "5.00",
            "category": "Dining",
            "occurred_on": str(TODAY),
            "user_id": priyas_id,
        },
    )

    assert created.status_code == 201
    saved = stored_row("transactions", created.json()["id"])
    assert str(saved["user_id"]) == me["id"]

    # It is in Alex's list and not added to Priya's.
    assert len(client.get("/transactions", headers=alex).json()) == 1
    assert len(client.get("/transactions", headers=priya["headers"]).json()) == 2


def test_auth_me_is_always_the_signed_in_user(client, alex, priya):
    alex_me = client.get("/auth/me", headers=alex).json()
    priya_me = client.get("/auth/me", headers=priya["headers"]).json()

    assert alex_me["id"] != priya_me["id"]
    assert alex_me["email"] != priya_me["email"]


# --- Every feature is in this file -----------------------------------------

# The first part of the path of every feature checked above (the import,
# /transactions/import, is checked in test_import.py). "/" and "/health" hold
# nobody's data.
COVERED = {
    "/auth", "/transactions", "/budgets", "/saving-goals", "/spending-summary", "/reports",
    "/bills", "/alerts",
}
NO_USER_DATA = {"/", "/health"}


def test_every_feature_has_two_user_tests():
    # MS-063: a new feature (bills, reports, alerts, ...) fails here until this
    # file shows Alex can't see or change Priya's data in it too.
    features = {"/" + path.split("/")[1] for path in app.openapi()["paths"]}

    missing = sorted(features - COVERED - NO_USER_DATA)

    assert not missing, (
        f"No two-user tests for {missing}. Add tests to this file showing Alex "
        f"can't see or change Priya's data there, then add the path to COVERED."
    )
