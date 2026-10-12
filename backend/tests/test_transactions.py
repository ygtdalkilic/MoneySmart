"""MS-038: transactions - create, list with filters, view, edit, delete.

Every test uses a brand-new account (see conftest.py), so it sees only the
rows it created itself and the seeded demo data cannot change a result.
Importing files is tested in test_import.py.
"""

from datetime import date, timedelta

import pytest


def add(client, headers, **overrides):
    fields = {
        "type": "EXPENSE",
        "amount": "10.00",
        "category": "Dining",
        "occurred_on": "2026-09-10",
        **overrides,
    }
    response = client.post("/transactions", headers=headers, json=fields)
    assert response.status_code == 201, response.text
    return response.json()


def make_goal(client, headers, name="Emergency Fund"):
    response = client.post(
        "/saving-goals",
        headers=headers,
        json={"name": name, "target_amount": "1000.00", "target_date": "2099-12-31"},
    )
    assert response.status_code == 201, response.text
    return response.json()


# CREATE


def test_create_returns_the_saved_transaction(client, signed_in):
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={
            "type": "EXPENSE",
            "amount": "12.50",
            "category": " dining ",
            "occurred_on": "2026-09-10",
            "note": "Lunch",
            "payment_method": "Debit",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["amount"] == 12.5
    assert body["category"] == "Dining"  # trimmed and matched to the shared list
    assert body["type"] == "EXPENSE"
    assert body["note"] == "Lunch"
    assert body["savings_goal_id"] is None


@pytest.mark.parametrize(
    ("change", "expected_status"),
    [
        ({"amount": "0"}, 422),
        ({"amount": "-5.00"}, 422),
        ({"amount": "1.234"}, 422),  # more than 2 decimals
        ({"type": "TRANSFER"}, 422),
        ({"category": "   "}, 422),
        ({"occurred_on": "not-a-date"}, 422),
        ({"occurred_on": str(date.today() + timedelta(days=1))}, 400),  # future
    ],
)
def test_create_refuses_bad_values(client, signed_in, change, expected_status):
    fields = {
        "type": "EXPENSE",
        "amount": "10.00",
        "category": "Dining",
        "occurred_on": "2026-09-10",
        **change,
    }

    response = client.post("/transactions", headers=signed_in, json=fields)

    assert response.status_code == expected_status
    assert client.get("/transactions", headers=signed_in).json() == []


def test_create_needs_every_required_field(client, signed_in):
    response = client.post(
        "/transactions", headers=signed_in, json={"type": "EXPENSE", "amount": "5"}
    )

    assert response.status_code == 422


def test_create_needs_a_signed_in_user(client):
    response = client.post(
        "/transactions",
        json={
            "type": "EXPENSE",
            "amount": "5",
            "category": "Dining",
            "occurred_on": "2026-09-10",
        },
    )

    assert response.status_code == 401


# LIST AND FILTERS


def test_list_is_newest_first(client, signed_in):
    add(client, signed_in, occurred_on="2026-09-01", note="oldest")
    add(client, signed_in, occurred_on="2026-09-20", note="newest")
    add(client, signed_in, occurred_on="2026-09-10", note="middle")

    notes = [t["note"] for t in client.get("/transactions", headers=signed_in).json()]

    assert notes == ["newest", "middle", "oldest"]


@pytest.fixture
def mixed(client, signed_in):
    add(client, signed_in, type="INCOME", category="Salary", amount="2000", occurred_on="2026-09-01")
    add(client, signed_in, category="Dining", amount="20", occurred_on="2026-09-05")
    add(client, signed_in, category="Groceries", amount="50", occurred_on="2026-09-15")
    add(client, signed_in, category="Dining", amount="30", occurred_on="2026-09-25")
    return signed_in


def amounts(client, headers, query):
    response = client.get(f"/transactions?{query}", headers=headers)
    assert response.status_code == 200
    return sorted(t["amount"] for t in response.json())


def test_filter_by_type(client, mixed):
    assert amounts(client, mixed, "type=INCOME") == [2000]
    assert amounts(client, mixed, "type=EXPENSE") == [20, 30, 50]


def test_filter_by_category_ignores_capitals_and_spaces(client, mixed):
    assert amounts(client, mixed, "category=Dining") == [20, 30]
    assert amounts(client, mixed, "category=dining") == [20, 30]


def test_filter_by_dates_includes_both_ends(client, mixed):
    assert amounts(client, mixed, "start_date=2026-09-05&end_date=2026-09-15") == [20, 50]
    assert amounts(client, mixed, "start_date=2026-09-16") == [30]
    assert amounts(client, mixed, "end_date=2026-09-04") == [2000]


def test_filters_work_together(client, mixed):
    query = "type=EXPENSE&category=Dining&start_date=2026-09-10"

    assert amounts(client, mixed, query) == [30]


def test_a_filter_that_matches_nothing_gives_an_empty_list(client, mixed):
    assert amounts(client, mixed, "category=Rent") == []


def test_end_date_before_start_date_is_refused(client, signed_in):
    response = client.get(
        "/transactions?start_date=2026-09-10&end_date=2026-09-01", headers=signed_in
    )

    assert response.status_code == 400


def test_an_unknown_type_filter_is_refused(client, signed_in):
    assert client.get("/transactions?type=TRANSFER", headers=signed_in).status_code == 422


# VIEW ONE


def test_view_one_transaction(client, signed_in):
    created = add(client, signed_in, note="find me")

    response = client.get(f"/transactions/{created['id']}", headers=signed_in)

    assert response.status_code == 200
    assert response.json()["note"] == "find me"


def test_viewing_a_transaction_that_does_not_exist_is_404(client, signed_in):
    missing = "00000000-0000-4000-8000-000000000000"

    assert client.get(f"/transactions/{missing}", headers=signed_in).status_code == 404


# EDIT


def test_edit_changes_only_the_fields_sent(client, signed_in):
    created = add(client, signed_in, amount="10.00", note="before")

    response = client.patch(
        f"/transactions/{created['id']}", headers=signed_in, json={"amount": "15.25"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["amount"] == 15.25
    assert body["note"] == "before"
    assert body["category"] == "Dining"


def test_edit_cleans_the_category_too(client, signed_in):
    created = add(client, signed_in)

    response = client.patch(
        f"/transactions/{created['id']}", headers=signed_in, json={"category": "  groceries"}
    )

    assert response.json()["category"] == "Groceries"


def test_a_note_can_be_cleared_with_null(client, signed_in):
    created = add(client, signed_in, note="remove me")

    response = client.patch(
        f"/transactions/{created['id']}", headers=signed_in, json={"note": None}
    )

    assert response.status_code == 200
    assert response.json()["note"] is None


def test_edit_refuses_an_empty_request_and_nulling_a_required_field(client, signed_in):
    created = add(client, signed_in)
    url = f"/transactions/{created['id']}"

    assert client.patch(url, headers=signed_in, json={}).status_code == 400
    assert client.patch(url, headers=signed_in, json={"amount": None}).status_code == 400
    assert client.patch(url, headers=signed_in, json={"amount": "-1"}).status_code == 422


def test_edit_cannot_move_a_transaction_into_the_future(client, signed_in):
    created = add(client, signed_in)
    tomorrow = str(date.today() + timedelta(days=1))

    response = client.patch(
        f"/transactions/{created['id']}", headers=signed_in, json={"occurred_on": tomorrow}
    )

    assert response.status_code == 400


def test_editing_a_transaction_that_does_not_exist_is_404(client, signed_in):
    missing = "00000000-0000-4000-8000-000000000000"

    response = client.patch(
        f"/transactions/{missing}", headers=signed_in, json={"amount": "5"}
    )

    assert response.status_code == 404


# DELETE


def test_delete_removes_the_transaction(client, signed_in):
    created = add(client, signed_in)
    url = f"/transactions/{created['id']}"

    assert client.delete(url, headers=signed_in).status_code == 204
    assert client.get(url, headers=signed_in).status_code == 404
    assert client.delete(url, headers=signed_in).status_code == 404


def test_deleting_an_expense_gives_the_budget_its_money_back(client, signed_in):
    budget = client.post(
        "/budgets",
        headers=signed_in,
        json={
            "category": "Dining",
            "amount": "100.00",
            "period_start": "2026-09-01",
            "period_end": "2026-09-30",
        },
    ).json()
    expense = add(client, signed_in, category="Dining", amount="40.00")

    spent = client.get(f"/budgets/{budget['id']}", headers=signed_in).json()["spent_amount"]
    assert spent == 40

    client.delete(f"/transactions/{expense['id']}", headers=signed_in)

    spent = client.get(f"/budgets/{budget['id']}", headers=signed_in).json()["spent_amount"]
    assert spent == 0


# SAVING GOALS


def test_an_expense_can_be_put_toward_my_goal_and_raises_its_progress(client, signed_in):
    goal = make_goal(client, signed_in)

    add(client, signed_in, category="Savings", amount="250.00", savings_goal_id=goal["id"])

    saved = client.get(f"/saving-goals/{goal['id']}", headers=signed_in).json()["saved_amount"]
    assert saved == 250


def test_only_an_expense_can_go_toward_a_goal(client, signed_in):
    goal = make_goal(client, signed_in)

    response = client.post(
        "/transactions",
        headers=signed_in,
        json={
            "type": "INCOME",
            "amount": "100.00",
            "category": "Gift",
            "occurred_on": "2026-09-10",
            "savings_goal_id": goal["id"],
        },
    )

    assert response.status_code == 400


def test_changing_a_goal_contribution_to_income_is_refused(client, signed_in):
    goal = make_goal(client, signed_in)
    created = add(client, signed_in, category="Savings", savings_goal_id=goal["id"])

    response = client.patch(
        f"/transactions/{created['id']}", headers=signed_in, json={"type": "INCOME"}
    )

    assert response.status_code == 400


def test_another_users_goal_cannot_be_used(client, signed_in, second_user):
    their_goal = make_goal(client, second_user, "Their Goal")

    response = client.post(
        "/transactions",
        headers=signed_in,
        json={
            "type": "EXPENSE",
            "amount": "10.00",
            "category": "Savings",
            "occurred_on": "2026-09-10",
            "savings_goal_id": their_goal["id"],
        },
    )

    assert response.status_code == 404
    assert client.get("/transactions", headers=signed_in).json() == []


# ONE USER NEVER SEES ANOTHER'S TRANSACTIONS
# (test_auth.py checks view, edit and delete by id; these cover list and export.)


def test_list_and_export_only_contain_my_own_transactions(client, signed_in, second_user):
    add(client, signed_in, note="mine")
    add(client, second_user, note="theirs")

    listed = client.get("/transactions", headers=signed_in).json()
    exported = client.get("/transactions/export", headers=signed_in).content.decode("utf-8-sig")

    assert [t["note"] for t in listed] == ["mine"]
    assert "mine" in exported
    assert "theirs" not in exported
