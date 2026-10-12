"""MS-031: clean up category names when saving, so budgets match transactions.

The task is finished when ' Dining ' and 'dining' count as the same category.
A budget counts the expenses whose category is exactly the same text, so both
sides are cleaned the same way before they are saved.
"""

from datetime import date, timedelta

import pytest

from app.categories import clean_category

PASSWORD = "Password123!"


@pytest.mark.parametrize(
    ("typed", "saved"),
    [
        (" Dining ", "Dining"),
        ("dining", "Dining"),
        ("DINING", "Dining"),
        ("\tgroceries\n", "Groceries"),
        ("savings", "Savings"),
        ("salary", "Salary"),
        # Not on the list: spaces are tidied, the letters are kept as typed.
        ("  Coffee   shops ", "Coffee shops"),
        ("pet care", "pet care"),
        ("   ", ""),
    ],
)
def test_clean_category(typed, saved):
    assert clean_category(typed) == saved


@pytest.fixture
def headers(client, fresh_email):
    token = client.post(
        "/auth/register",
        json={"email": fresh_email, "password": PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_budget(client, headers, category):
    today = date.today()
    return client.post(
        "/budgets",
        headers=headers,
        json={
            "category": category,
            "amount": "100.00",
            "period_start": str(today - timedelta(days=5)),
            "period_end": str(today + timedelta(days=25)),
        },
    )


def add_expense(client, headers, category, amount):
    return client.post(
        "/transactions",
        headers=headers,
        json={
            "type": "EXPENSE",
            "amount": amount,
            "category": category,
            "occurred_on": str(date.today()),
        },
    )


# The case the task names.
def test_a_dining_budget_counts_expenses_typed_in_any_case_or_spacing(client, headers):
    budget = create_budget(client, headers, " Dining ")

    assert budget.status_code == 201
    assert budget.json()["category"] == "Dining"

    add_expense(client, headers, "dining", "10.00")
    add_expense(client, headers, "DINING ", "15.00")
    add_expense(client, headers, "Dining", "5.00")

    budget = client.get(f"/budgets/{budget.json()['id']}", headers=headers).json()

    assert float(budget["spent_amount"]) == 30.00


def test_a_transaction_is_saved_with_the_lists_spelling(client, headers):
    response = add_expense(client, headers, "  groceries ", "20.00")

    assert response.status_code == 201
    assert response.json()["category"] == "Groceries"


def test_editing_a_transaction_cleans_the_new_category(client, headers):
    created = add_expense(client, headers, "Dining", "20.00").json()

    response = client.patch(
        f"/transactions/{created['id']}",
        headers=headers,
        json={"category": " transport"},
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Transport"


def test_editing_a_budget_cleans_the_new_category(client, headers):
    created = create_budget(client, headers, "Dining").json()

    response = client.patch(
        f"/budgets/{created['id']}",
        headers=headers,
        json={"category": "groceries  "},
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Groceries"


# Before cleaning, "dining" and "Dining" in the same month were two budgets.
def test_the_same_category_in_a_different_case_is_a_duplicate_budget(client, headers):
    assert create_budget(client, headers, "Dining").status_code == 201

    second = create_budget(client, headers, "dining")

    assert second.status_code == 409


@pytest.mark.parametrize("path", ["/budgets", "/transactions"])
def test_a_category_of_only_spaces_is_refused(client, headers, path):
    if path == "/budgets":
        response = create_budget(client, headers, "   ")
    else:
        response = add_expense(client, headers, "   ", "1.00")

    assert response.status_code == 422


def test_filtering_the_list_by_category_ignores_case_and_spaces(client, headers):
    add_expense(client, headers, "Dining", "12.00")
    add_expense(client, headers, "Groceries", "40.00")

    response = client.get(
        "/transactions",
        headers=headers,
        params={"category": " dining"},
    )

    assert [t["category"] for t in response.json()] == ["Dining"]
