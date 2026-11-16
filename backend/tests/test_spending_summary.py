"""The wording of GET /spending-summary.

The month is only partly over when the summary is read, so it must not say
"you spent 100% less" on the 1st. It states the amounts and lets the reader
compare. Each test uses a fresh account.
"""

from datetime import date

TODAY = date.today()


def last_month_day():
    index = TODAY.year * 12 + (TODAY.month - 1) - 1
    return str(date(index // 12, index % 12 + 1, 10))


def spend(client, headers, amount, occurred_on):
    response = client.post(
        "/transactions",
        headers=headers,
        json={"type": "EXPENSE", "amount": amount, "category": "Dining",
              "occurred_on": occurred_on},
    )
    assert response.status_code == 201, response.text


def test_nothing_spent_yet_this_month_is_said_plainly(client, signed_in):
    spend(client, signed_in, "80.00", last_month_day())

    result = client.get("/spending-summary", headers=signed_in).json()

    assert result["available"] is True
    assert result["summary"] == "No spending recorded yet this month."


def test_a_partly_spent_month_states_both_amounts_instead_of_a_percentage(client, signed_in):
    spend(client, signed_in, "80.00", last_month_day())
    spend(client, signed_in, "12.50", str(TODAY))

    result = client.get("/spending-summary", headers=signed_in).json()

    assert result["summary"] == (
        "So far this month you have spent $12.50; last month you spent $80.00 in total."
    )
    assert "%" not in result["summary"]


def test_no_history_means_no_summary(client, signed_in):
    result = client.get("/spending-summary", headers=signed_in).json()

    assert result["available"] is False
    assert result["summary"] is None


def test_cents_do_not_drift_in_the_totals_or_the_percentage(client, signed_in):
    # $200.00 last month, $202.10 this month: exactly 1.05% more, which
    # rounds to 1.1. Summed as float, 202.10 - 200 is 2.09999..., which
    # rounded to 1.0. Many small amounts check that the totals stay exact.
    spend(client, signed_in, "200.00", last_month_day())
    for _ in range(10):
        spend(client, signed_in, "0.10", str(TODAY))
    spend(client, signed_in, "201.10", str(TODAY))

    result = client.get("/spending-summary", headers=signed_in).json()

    assert result["current_month"] == 202.10
    assert result["previous_month"] == 200.00
    assert result["percent_change"] == 1.1
    assert "$202.10" in result["summary"]
