"""MS-105: copy last month's budgets into this month.

POST /budgets/copy creates, for every category budgeted in from_month, the
same budget in to_month, unless to_month already has one for that category.
Both months default: last month into this month.

That Priya's budgets are never copied for Alex is in test_two_users.py, and
that the route needs a login is checked for every route by
test_every_route_needs_login.py.
"""

from datetime import date
from decimal import Decimal

import pytest

TODAY = date.today()


def month(months_back=0):
    """"2026-11" for this month, "2026-10" for one month back, and so on."""
    index = TODAY.year * 12 + (TODAY.month - 1) - months_back
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


THIS_MONTH, LAST_MONTH = month(0), month(1)


def money(value):
    """Amounts arrive as JSON numbers; compare them as exact decimals."""
    return Decimal(str(value))


@pytest.fixture
def add(client, signed_in):
    def add_budget(month_key, category, amount, **extra):
        response = client.post(
            "/budgets",
            headers=signed_in,
            json={"category": category, "amount": amount, "month": month_key, **extra},
        )
        assert response.status_code == 201, response.text
        return response.json()

    return add_budget


def copy(client, headers, **months):
    return client.post("/budgets/copy", headers=headers, json=months)


def months_budgets(client, headers, month_key):
    return {
        b["category"]: b
        for b in client.get("/budgets", headers=headers).json()
        if b["month"] == month_key
    }


def test_every_budget_from_last_month_is_created(client, signed_in, add):
    add(LAST_MONTH, "Dining", "200.00", alert_threshold_percent=90, note="birthday month")
    add(LAST_MONTH, "Groceries", "450.50")

    response = copy(client, signed_in)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["from_month"] == LAST_MONTH
    assert body["to_month"] == THIS_MONTH
    assert body["skipped"] == []
    assert [b["category"] for b in body["created"]] == ["Dining", "Groceries"]

    now = months_budgets(client, signed_in, THIS_MONTH)
    assert money(now["Dining"]["amount"]) == Decimal("200.00")
    assert now["Dining"]["alert_threshold_percent"] == 90
    assert money(now["Groceries"]["amount"]) == Decimal("450.50")
    assert now["Groceries"]["alert_threshold_percent"] == 80
    # A note describes the month it was written in, so it stays behind.
    assert now["Dining"]["note"] is None


def test_last_months_budgets_are_left_as_they_were(client, signed_in, add):
    before = add(LAST_MONTH, "Dining", "200.00")

    copy(client, signed_in)

    after = months_budgets(client, signed_in, LAST_MONTH)["Dining"]
    assert after["id"] == before["id"]
    assert money(after["amount"]) == money(before["amount"])


def test_a_category_this_month_already_has_is_skipped(client, signed_in, add):
    add(LAST_MONTH, "Dining", "200.00")
    add(LAST_MONTH, "Groceries", "450.00")
    mine = add(THIS_MONTH, "Dining", "250.00")

    response = copy(client, signed_in)

    assert response.status_code == 201
    assert [b["category"] for b in response.json()["created"]] == ["Groceries"]
    assert response.json()["skipped"] == ["Dining"]
    # The budget already set for this month keeps its own limit.
    dining = months_budgets(client, signed_in, THIS_MONTH)["Dining"]
    assert dining["id"] == mine["id"]
    assert money(dining["amount"]) == Decimal("250.00")


def test_both_months_empty_creates_nothing(client, signed_in):
    response = copy(client, signed_in)

    assert response.status_code == 200
    assert response.json()["created"] == []
    assert response.json()["skipped"] == []


def test_copying_twice_creates_nothing_the_second_time(client, signed_in, add):
    # What a double click on the button does.
    add(LAST_MONTH, "Dining", "200.00")
    assert copy(client, signed_in).status_code == 201

    again = copy(client, signed_in)

    assert again.status_code == 200
    assert again.json()["created"] == []
    assert again.json()["skipped"] == ["Dining"]
    assert len(months_budgets(client, signed_in, THIS_MONTH)) == 1


def test_a_copied_budget_counts_this_months_spending_straight_away(client, signed_in, add):
    add(LAST_MONTH, "Dining", "200.00")
    client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "50.00", "category": "Dining",
              "occurred_on": str(TODAY)},
    )

    created = copy(client, signed_in).json()["created"][0]

    assert money(created["spent_amount"]) == Decimal("50.00")
    assert money(created["remaining_amount"]) == Decimal("150.00")


def test_any_two_months_can_be_named(client, signed_in, add):
    add(month(3), "Transport", "120.00")

    response = copy(client, signed_in, from_month=month(3), to_month=month(-1))

    assert response.status_code == 201
    created = response.json()["created"][0]
    assert created["month"] == month(-1)
    assert created["period_start"].endswith("-01")


def test_naming_only_the_target_copies_from_the_month_before_it(client, signed_in, add):
    add(month(2), "Transport", "120.00")

    response = copy(client, signed_in, to_month=month(1))

    assert response.json()["from_month"] == month(2)
    assert [b["category"] for b in response.json()["created"]] == ["Transport"]


def test_an_empty_request_body_means_last_month_into_this_month(client, signed_in, add):
    add(LAST_MONTH, "Dining", "200.00")

    response = client.post("/budgets/copy", headers=signed_in)

    assert response.status_code == 201
    assert response.json()["to_month"] == THIS_MONTH


def test_copying_a_month_onto_itself_is_refused(client, signed_in):
    response = copy(client, signed_in, from_month=THIS_MONTH, to_month=THIS_MONTH)

    assert response.status_code == 400
    assert response.json()["detail"] == "Choose two different months to copy between"


@pytest.mark.parametrize("bad", ["2026-13", "2026-1", "November", "2026-11-01"])
def test_a_month_that_is_not_yyyy_mm_is_refused(client, signed_in, bad):
    assert copy(client, signed_in, from_month=bad).status_code == 422
