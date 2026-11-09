"""A budget covers one calendar month, and only one per category per month.

The bug this guards against was found by walking the app: period_start and
period_end were free dates, so "Dining, 1-30 November" and "Dining, 20 October
- 18 November" could both exist. Both covered today, so the budgets screen
counted both as current, added their limits together ($700 for what the user
thought was a $200 budget), and measured the same expense against each.
"""

import calendar
from datetime import date, timedelta

import pytest

TODAY = date.today()
THIS_MONTH = f"{TODAY.year:04d}-{TODAY.month:02d}"


def month_start(months_back=0):
    index = TODAY.year * 12 + (TODAY.month - 1) - months_back
    return date(index // 12, index % 12 + 1, 1)


def month_end(first):
    return first.replace(day=calendar.monthrange(first.year, first.month)[1])


def key(first):
    return f"{first.year:04d}-{first.month:02d}"


def make(client, headers, **body):
    return client.post(
        "/budgets",
        headers=headers,
        json={"category": "Dining", "amount": "200.00", **body},
    )


@pytest.fixture
def headers(signed_in):
    return signed_in


# --------------------------------------------------------------- the month

def test_a_budget_is_created_from_a_month(client, headers):
    response = make(client, headers, month=THIS_MONTH)

    assert response.status_code == 201, response.text
    budget = response.json()
    assert budget["month"] == THIS_MONTH
    assert budget["period_start"] == str(month_start())
    assert budget["period_end"] == str(month_end(month_start()))


def test_every_budget_says_which_month_it_covers(client, headers):
    """The screen shows the month, so the API gives it rather than making
    each page work it out from two dates."""
    make(client, headers, month=THIS_MONTH)

    [budget] = client.get("/budgets", headers=headers).json()

    assert budget["month"] == THIS_MONTH
    assert budget["month_label"] == (
        f"{calendar.month_name[TODAY.month]} {TODAY.year}"
    )


def test_february_gets_the_right_last_day(client, headers):
    """28 days most years, 29 in a leap year. 2028 is a leap year."""
    plain = make(client, headers, month="2027-02").json()
    assert plain["period_end"] == "2027-02-28"

    leap = make(client, headers, category="Transport", month="2028-02").json()
    assert leap["period_end"] == "2028-02-29"


@pytest.mark.parametrize(
    "bad", ["2026-13", "2026-00", "26-11", "2026-1", "", "November", "2026/11"]
)
def test_a_month_that_is_not_a_month_is_refused(client, headers, bad):
    assert make(client, headers, month=bad).status_code == 422


# -------------------------------------------- free date ranges are refused

def test_a_period_that_is_not_a_whole_month_is_refused(client, headers):
    """Mid-month to mid-next-month is exactly the shape that caused the bug."""
    response = make(
        client,
        headers,
        period_start=str(month_start() + timedelta(days=14)),
        period_end=str(month_end(month_start()) + timedelta(days=14)),
    )

    assert response.status_code == 422
    assert "whole calendar month" in response.text


def test_a_whole_month_spelled_out_as_dates_still_works(client, headers):
    """Older callers that send the two dates keep working, as long as they
    spell out exactly one month."""
    response = make(
        client,
        headers,
        period_start=str(month_start()),
        period_end=str(month_end(month_start())),
    )

    assert response.status_code == 201, response.text
    assert response.json()["month"] == THIS_MONTH


def test_half_a_period_is_refused(client, headers):
    """One date on its own says nothing about which month is meant."""
    response = make(client, headers, period_start=str(month_start()))

    assert response.status_code == 422


def test_month_and_dates_together_are_refused(client, headers):
    """Two ways of saying the period could disagree; refuse rather than guess."""
    response = make(
        client,
        headers,
        month=THIS_MONTH,
        period_start=str(month_start()),
        period_end=str(month_end(month_start())),
    )

    assert response.status_code == 422


def test_a_budget_with_no_month_at_all_is_refused(client, headers):
    assert make(client, headers).status_code == 422


# ------------------------------------------------- one per category, per month

def test_a_second_budget_for_the_same_category_and_month_is_refused(
    client, headers
):
    assert make(client, headers, month=THIS_MONTH).status_code == 201

    second = make(client, headers, amount="500.00", month=THIS_MONTH)

    assert second.status_code == 409
    assert "already a budget for this category in that month" in second.text


def test_the_same_category_in_a_different_month_is_fine(client, headers):
    assert make(client, headers, month=THIS_MONTH).status_code == 201
    assert make(client, headers, month=key(month_start(1))).status_code == 201


def test_the_budgeted_limit_cannot_be_inflated_by_overlapping_budgets(
    client, headers
):
    """The whole point. Before this rule, a second overlapping budget made the
    screen's "Budgeted limit" grow and counted one expense twice."""
    make(client, headers, amount="200.00", month=THIS_MONTH)
    # The shape that used to be allowed.
    make(
        client,
        headers,
        amount="500.00",
        period_start=str(month_start(1) + timedelta(days=19)),
        period_end=str(month_start() + timedelta(days=17)),
    )

    client.post(
        "/transactions",
        headers=headers,
        json={
            "type": "EXPENSE",
            "amount": "100.00",
            "category": "Dining",
            "occurred_on": str(TODAY),
        },
    )

    current = [
        b
        for b in client.get("/budgets", headers=headers).json()
        if b["period_start"] <= str(TODAY) <= b["period_end"]
    ]

    assert len(current) == 1, "only one budget per category can cover today"
    assert float(current[0]["amount"]) == 200.00
    assert float(current[0]["spent_amount"]) == 100.00, (
        "the expense must be counted once, not once per overlapping budget"
    )


def test_editing_a_budget_onto_another_months_budget_is_refused(client, headers):
    make(client, headers, month=THIS_MONTH)
    other = make(client, headers, month=key(month_start(1))).json()

    moved = client.patch(
        f"/budgets/{other['id']}", headers=headers, json={"month": THIS_MONTH}
    )

    assert moved.status_code == 409


# ------------------------------------------------------------------ editing

def test_a_budget_can_be_moved_to_another_month(client, headers):
    budget = make(client, headers, month=THIS_MONTH).json()
    target = key(month_start(2))

    response = client.patch(
        f"/budgets/{budget['id']}", headers=headers, json={"month": target}
    )

    assert response.status_code == 200, response.text
    assert response.json()["month"] == target
    assert response.json()["period_start"] == str(month_start(2))


def test_changing_only_the_amount_leaves_the_month_alone(client, headers):
    budget = make(client, headers, month=THIS_MONTH).json()

    response = client.patch(
        f"/budgets/{budget['id']}", headers=headers, json={"amount": "350.00"}
    )

    assert response.status_code == 200, response.text
    assert response.json()["month"] == THIS_MONTH
    assert float(response.json()["amount"]) == 350.00


def test_editing_a_budget_onto_a_ragged_period_is_refused(client, headers):
    budget = make(client, headers, month=THIS_MONTH).json()

    response = client.patch(
        f"/budgets/{budget['id']}",
        headers=headers,
        json={
            "period_start": str(month_start()),
            "period_end": str(month_end(month_start()) - timedelta(days=1)),
        },
    )

    assert response.status_code == 422
    assert "whole calendar month" in response.text
