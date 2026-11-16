"""Categories: cleaned when saved (MS-031) and limited to a fixed list (MS-052).

MS-031 is finished when ' Dining ' and 'dining' count as the same category.
A budget counts the expenses whose category is exactly the same text, so both
sides are cleaned the same way before they are saved.

MS-052 is finished when no typed-in categories are left anywhere: the API only
accepts names on the list (the right list for the transaction's type), and an
import saves a category it doesn't know as "Other" and says so.
"""

import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import categories
from app.categories import clean_category

PASSWORD = "Password123!"

FRONTEND_CATEGORIES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "categories.js"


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
            "month": f"{today.year:04d}-{today.month:02d}",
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


# --- MS-052: a fixed list -------------------------------------------------


def add_transaction(client, headers, type_, category):
    return client.post(
        "/transactions",
        headers=headers,
        json={
            "type": type_,
            "amount": "10.00",
            "category": category,
            "occurred_on": str(date.today()),
        },
    )


def import_rows(client, headers, *rows):
    content = "date,type,category,amount\n" + "".join(f"{row}\n" for row in rows)
    return client.post(
        "/transactions/import",
        headers=headers,
        files={"file": ("transactions.csv", content, "text/csv")},
    )


@pytest.mark.parametrize("category", ["Coffee", "Misc", "Food & drink"])
def test_a_transaction_with_a_category_not_on_the_list_is_refused(client, headers, category):
    response = add_transaction(client, headers, "EXPENSE", category)

    assert response.status_code == 422
    assert "category must be one of" in response.text


@pytest.mark.parametrize(
    ("type_", "category"),
    [("EXPENSE", "Salary"), ("INCOME", "Dining"), ("INCOME", "Savings")],
)
def test_a_category_from_the_other_types_list_is_refused(client, headers, type_, category):
    response = add_transaction(client, headers, type_, category)

    assert response.status_code == 400
    assert f"{category} is not an {type_.lower()} category" in response.json()["detail"]


@pytest.mark.parametrize("type_", ["EXPENSE", "INCOME"])
def test_other_is_allowed_for_both_types(client, headers, type_):
    response = add_transaction(client, headers, type_, "other")

    assert response.status_code == 201
    assert response.json()["category"] == "Other"


def test_changing_only_the_type_cannot_leave_a_category_that_does_not_fit(client, headers):
    dining = add_transaction(client, headers, "EXPENSE", "Dining").json()

    response = client.patch(
        f"/transactions/{dining['id']}",
        headers=headers,
        json={"type": "INCOME"},
    )

    assert response.status_code == 400
    assert client.get(f"/transactions/{dining['id']}", headers=headers).json()["type"] == "EXPENSE"


@pytest.mark.parametrize("category", ["Coffee", "Savings", "Salary"])
def test_a_budget_needs_a_spending_category_from_the_list(client, headers, category):
    response = create_budget(client, headers, category)

    assert response.status_code == 422
    assert "category must be one of" in response.text


def test_a_budget_can_be_for_other(client, headers):
    response = create_budget(client, headers, "OTHER")

    assert response.status_code == 201
    assert response.json()["category"] == "Other"


def test_editing_a_budget_to_a_category_not_on_the_list_is_refused(client, headers):
    budget = create_budget(client, headers, "Dining").json()

    response = client.patch(
        f"/budgets/{budget['id']}",
        headers=headers,
        json={"category": "Coffee"},
    )

    assert response.status_code == 422


def test_an_import_saves_unknown_categories_as_other_and_says_so(client, headers):
    today = date.today()

    response = import_rows(
        client,
        headers,
        f"{today},EXPENSE,Coffee,4.50",       # row 2: not on the list
        f"{today},EXPENSE,salary,30.00",      # row 3: on the list, but for income
        f"{today},EXPENSE, dining ,12.00",    # row 4: on the list, only tidied
        f"{today},INCOME,Bonus,100.00",       # row 5: not on the list
    )

    assert response.status_code == 200
    reply = response.json()
    assert reply["saved"] == 4
    assert reply["changed"] == [
        {"row": 2, "change": 'category "Coffee" is not on the category list, saved as Other'},
        {"row": 3, "change": 'category "Salary" is not an expense category, saved as Other'},
        {"row": 5, "change": 'category "Bonus" is not on the category list, saved as Other'},
    ]

    saved = client.get("/transactions", headers=headers).json()
    assert sorted(t["category"] for t in saved) == ["Dining", "Other", "Other", "Other"]


def test_a_refused_import_row_is_not_listed_as_changed(client, headers):
    today = date.today()

    response = import_rows(
        client,
        headers,
        f"{today},EXPENSE,Coffee,4.50",
        f"{today},EXPENSE,Coffee,4.50",       # same as row 2: saved too
        f"{today},EXPENSE,Coffee,-1",         # bad amount: refused
    )

    reply = response.json()
    assert reply["saved"] == 2
    assert [error["row"] for error in reply["errors"]] == [4]
    # Rows 2 and 3 were saved as Other; the refused row 4 is not listed.
    assert {change["row"] for change in reply["changed"]} == {2, 3}


def _frontend_list(source, name):
    """A list or string constant from frontend/src/categories.js."""
    match = re.search(rf"export const {name} = (\[[^\]]*\]|'[^']*')", source)
    assert match, f"{name} is missing from frontend/src/categories.js"
    return re.findall(r"'([^']*)'", match.group(1))


def test_the_frontend_offers_exactly_the_backends_list():
    source = FRONTEND_CATEGORIES.read_text(encoding="utf-8")

    assert _frontend_list(source, "EXPENSE_CATEGORIES") == categories.EXPENSE_CATEGORIES
    assert _frontend_list(source, "INCOME_CATEGORIES") == categories.INCOME_CATEGORIES
    assert _frontend_list(source, "SAVINGS_CATEGORY") == [categories.SAVINGS_CATEGORY]
    assert _frontend_list(source, "OTHER_CATEGORY") == [categories.OTHER_CATEGORY]
