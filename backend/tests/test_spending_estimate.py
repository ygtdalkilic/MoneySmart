"""MS-054: GET /spending-summary/estimate, the next-month estimate per category.

The estimate is the average of the last 3 full calendar months, per category.
These tests pin down every rule in that sentence:

  - only expenses count; income and money put toward a savings goal do not
  - the current (unfinished) month does not count
  - months before the user's first transaction do not count (no records yet)
  - a category with nothing in one of the months counts $0 for that month
  - a "sudden jump" is flagged only when last month is more than 50% AND more
    than $50 above the month before
  - the wording describes; it never gives advice

Dates are worked out from today, so the tests do not go stale. Every test uses
a fresh account, so the seeded data cannot change the result.
"""

import calendar
from datetime import date

import pytest

TODAY = date.today()


def month_start(months_back):
    index = TODAY.year * 12 + (TODAY.month - 1) - months_back
    return date(index // 12, index % 12 + 1, 1)


def day_in(months_back, day=10):
    return str(month_start(months_back).replace(day=day))


def name_of(months_back):
    return calendar.month_name[month_start(months_back).month]


def add(client, headers, amount, category, months_back, **extra):
    body = {
        "type": "EXPENSE",
        "amount": amount,
        "category": category,
        "occurred_on": day_in(months_back),
        **extra,
    }
    response = client.post("/transactions", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def estimate(client, headers):
    response = client.get("/spending-summary/estimate", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def by_category(result):
    return {c["category"]: c for c in result["categories"]}


def test_estimate_is_the_average_of_the_last_three_full_months(client, signed_in):
    add(client, signed_in, "30.00", "Dining", 3)
    add(client, signed_in, "60.00", "Dining", 2)
    add(client, signed_in, "90.00", "Dining", 1)
    # Two purchases in one month add up before the average is taken.
    add(client, signed_in, "10.00", "Groceries", 1)
    add(client, signed_in, "20.00", "Groceries", 1)

    result = estimate(client, signed_in)

    assert result["available"] is True
    assert result["months"] == [
        month_start(3).strftime("%Y-%m"),
        month_start(2).strftime("%Y-%m"),
        month_start(1).strftime("%Y-%m"),
    ]
    categories = by_category(result)
    assert categories["Dining"]["estimate"] == "60.00"
    # $30 in one month, nothing in the other two: (0 + 0 + 30) / 3.
    assert categories["Groceries"]["estimate"] == "10.00"
    assert "based on your average for" in categories["Dining"]["reason"]


def test_the_estimate_is_rounded_to_cents(client, signed_in):
    add(client, signed_in, "10.00", "Dining", 3)
    add(client, signed_in, "10.00", "Dining", 2)
    add(client, signed_in, "10.01", "Dining", 1)

    # 30.01 / 3 = 10.00333...
    assert by_category(estimate(client, signed_in))["Dining"]["estimate"] == "10.00"


def test_categories_are_listed_biggest_estimate_first(client, signed_in):
    add(client, signed_in, "20.00", "Dining", 1)
    add(client, signed_in, "300.00", "Rent", 1)
    add(client, signed_in, "80.00", "Groceries", 1)

    result = estimate(client, signed_in)

    assert [c["category"] for c in result["categories"]] == ["Rent", "Groceries", "Dining"]


def test_a_user_with_less_than_three_months_of_history_averages_only_those(client, signed_in):
    # First transaction two months ago: the month before that is not counted
    # as a $0 month, because there were no records yet.
    add(client, signed_in, "60.00", "Dining", 2)
    add(client, signed_in, "90.00", "Dining", 1)

    result = estimate(client, signed_in)

    assert len(result["months"]) == 2
    assert by_category(result)["Dining"]["estimate"] == "75.00"


def test_a_new_user_gets_available_false(client, signed_in):
    assert estimate(client, signed_in) == {
        "available": False,
        "months": [],
        "categories": [],
    }


def test_spending_only_in_the_current_month_is_not_enough(client, signed_in):
    add(client, signed_in, "50.00", "Dining", 0, occurred_on=str(TODAY))

    assert estimate(client, signed_in)["available"] is False


def test_the_current_month_is_not_part_of_the_average(client, signed_in):
    add(client, signed_in, "40.00", "Dining", 1)
    add(client, signed_in, "500.00", "Dining", 0, occurred_on=str(TODAY))

    assert by_category(estimate(client, signed_in))["Dining"]["estimate"] == "40.00"


def test_income_and_goal_contributions_are_not_spending(client, signed_in):
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={
            "name": "Laptop",
            "target_amount": "1000.00",
            "target_date": str(TODAY.replace(year=TODAY.year + 1)),
        },
    ).json()
    add(client, signed_in, "40.00", "Dining", 1)
    add(client, signed_in, "200.00", "Savings", 1, savings_goal_id=goal["id"])
    client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "INCOME", "amount": "2500.00", "category": "Salary",
              "occurred_on": day_in(1)},
    )

    result = estimate(client, signed_in)

    assert list(by_category(result)) == ["Dining"]


# --- Sudden jumps -----------------------------------------------------------

def test_a_big_jump_is_flagged_with_both_months_and_amounts(client, signed_in):
    add(client, signed_in, "95.00", "Dining", 2)
    add(client, signed_in, "240.00", "Dining", 1)

    dining = by_category(estimate(client, signed_in))["Dining"]

    assert dining["jump"] == {
        "from_month": month_start(2).strftime("%Y-%m"),
        "from": "95.00",
        "to_month": month_start(1).strftime("%Y-%m"),
        "to": "240.00",
        "percent": 152.6,
    }
    assert dining["estimate"] == "167.50"
    assert f"Up from $95.00 in {name_of(2)} to $240.00 in {name_of(1)}." in dining["reason"]


@pytest.mark.parametrize(
    "before, latest",
    [
        ("20.00", "45.00"),    # +125%, but only +$25
        ("200.00", "280.00"),  # +$80, but only +40%
        ("200.00", "300.00"),  # +$100 and exactly +50%: "more than" is not met
        ("100.00", "60.00"),   # spending went down
    ],
)
def test_a_jump_needs_both_more_than_50_percent_and_more_than_50_dollars(
    client, signed_in, before, latest
):
    add(client, signed_in, before, "Dining", 2)
    add(client, signed_in, latest, "Dining", 1)

    assert by_category(estimate(client, signed_in))["Dining"]["jump"] is None


def test_a_category_that_was_zero_the_month_before_is_not_a_jump(client, signed_in):
    add(client, signed_in, "10.00", "Groceries", 2)
    add(client, signed_in, "400.00", "Dining", 1)

    assert by_category(estimate(client, signed_in))["Dining"]["jump"] is None


# --- Wording and access -----------------------------------------------------

def test_the_wording_describes_and_never_gives_advice(client, signed_in):
    add(client, signed_in, "95.00", "Dining", 2)
    add(client, signed_in, "240.00", "Dining", 1)
    add(client, signed_in, "50.00", "Groceries", 1)

    reasons = [c["reason"].lower() for c in estimate(client, signed_in)["categories"]]

    assert reasons
    for reason in reasons:
        for advice in ("should", "try", "recommend", "consider"):
            assert advice not in reason


def test_estimate_needs_a_signed_in_user(client):
    assert client.get("/spending-summary/estimate").status_code == 401


def test_another_users_spending_is_never_counted(client, signed_in, second_user):
    add(client, signed_in, "40.00", "Dining", 1)
    add(client, second_user, "999.00", "Dining", 1)
    add(client, second_user, "500.00", "Shopping", 1)

    result = estimate(client, signed_in)

    assert list(by_category(result)) == ["Dining"]
    # One month of history, so the average is that month: $40, not mixed with
    # the other account's $999.
    assert by_category(result)["Dining"]["estimate"] == "40.00"
