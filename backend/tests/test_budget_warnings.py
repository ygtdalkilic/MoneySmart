"""MS-032: budget warnings (backend).

GET /budgets/warnings returns the signed-in user's budgets that are nearly used
up (WARNING, from the budget's own threshold, 80% by default) or over
(EXCEEDED, 100% or more), for budgets whose period covers today. Each test uses
a fresh account, so the seeded data cannot change the result.
"""

import calendar
from datetime import date, timedelta

import pytest

PASSWORD = "Password123!"

TODAY = date.today()

# Budgets cover a calendar month (change 002), so tests name a month rather
# than a pair of dates.
def month_of(day):
    return f"{day.year:04d}-{day.month:02d}"


def months_back(count):
    """The month `count` months before this one, as "YYYY-MM"."""
    index = TODAY.year * 12 + (TODAY.month - 1) - count
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


THIS_MONTH = month_of(TODAY)


def sign_up(client, email):
    token = client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def last_day_of(month):
    """The last day of "YYYY-MM"."""
    year, number = (int(part) for part in month.split("-"))
    return date(year, number, calendar.monthrange(year, number)[1])


def budget_with_spending(
    client,
    headers,
    category,
    spent,
    *,
    threshold=80,
    month=None,
):
    """A $100 budget with `spent` dollars of expenses inside its month."""
    month = month or THIS_MONTH
    budget = client.post(
        "/budgets",
        headers=headers,
        json={
            "category": category,
            "amount": "100.00",
            "month": month,
            "alert_threshold_percent": threshold,
        },
    )

    assert budget.status_code == 201, budget.text

    if spent:
        expense = client.post(
            "/transactions",
            headers=headers,
            json={
                "type": "EXPENSE",
                "amount": spent,
                "category": category,
                # Inside the budget's month, and never in the future.
                "occurred_on": str(min(last_day_of(month), TODAY)),
            },
        )

        assert expense.status_code == 201, expense.text

    return budget.json()


def warnings(client, headers, **params):
    response = client.get("/budgets/warnings", headers=headers, params=params)

    assert response.status_code == 200, response.text

    return response.json()


@pytest.fixture
def headers(client, fresh_email):
    return sign_up(client, fresh_email)


def test_only_nearly_used_up_and_over_budgets_are_returned_worst_first(client, headers):
    budget_with_spending(client, headers, "Groceries", "50.00")     # OK
    budget_with_spending(client, headers, "Dining", "85.00")        # WARNING
    budget_with_spending(client, headers, "Health", "80.00")        # WARNING, exactly 80%
    budget_with_spending(client, headers, "Transport", "120.00")    # EXCEEDED
    budget_with_spending(client, headers, "Rent", "100.00")         # EXCEEDED, exactly 100%
    budget_with_spending(client, headers, "Shopping", None)         # OK, nothing spent

    result = warnings(client, headers)

    assert [(b["category"], b["alert_status"]) for b in result] == [
        ("Transport", "EXCEEDED"),
        ("Rent", "EXCEEDED"),
        ("Dining", "WARNING"),
        ("Health", "WARNING"),
    ]


def test_each_warning_carries_what_the_screen_needs(client, headers):
    budget = budget_with_spending(client, headers, "Dining", "85.00")

    [warning] = warnings(client, headers)

    assert warning["id"] == budget["id"]
    assert float(warning["amount"]) == 100.00
    assert float(warning["spent_amount"]) == 85.00
    assert float(warning["remaining_amount"]) == 15.00
    assert float(warning["spent_percent"]) == 85.0
    assert warning["alert_threshold_percent"] == 80


def test_no_warnings_gives_an_empty_list(client, headers):
    budget_with_spending(client, headers, "Groceries", "10.00")

    assert warnings(client, headers) == []


def test_the_budgets_own_threshold_decides_when_it_warns(client, headers):
    budget_with_spending(client, headers, "Dining", "60.00", threshold=50)
    budget_with_spending(client, headers, "Groceries", "85.00", threshold=90)

    assert [b["category"] for b in warnings(client, headers)] == ["Dining"]


def test_a_budget_from_an_earlier_period_is_not_a_warning_today(client, headers):
    last_month = months_back(1)
    budget_with_spending(client, headers, "Dining", "150.00", month=last_month)

    assert warnings(client, headers) == []

    # Asking about a day inside that month still finds it.
    on_that_day = warnings(
        client, headers, active_on=str(last_day_of(last_month))
    )

    assert [b["category"] for b in on_that_day] == ["Dining"]


def test_another_users_budgets_never_appear(client, headers, fresh_email):
    budget_with_spending(client, headers, "Dining", "150.00")

    other = sign_up(client, fresh_email.replace("test-", "test-other-"))

    assert warnings(client, other) == []


def test_warnings_need_a_signed_in_user(client):
    response = client.get("/budgets/warnings")

    assert response.status_code == 401
