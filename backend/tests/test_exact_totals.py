"""MS-095: budgets, warnings and export give the right numbers, to the cent.

The other test files mostly check a status ("WARNING") or that a response
came back. These check the amounts themselves: what a budget has spent and
has left, the numbers in the warnings list at exactly 80% and 100%, and that
the CSV export adds up to the same totals as the list it came from.

Every test uses a fresh account (the signed_in and second_user fixtures), so
the seeded data cannot change a total. Amounts are compared as Decimal: the
API sends them as JSON numbers, and a total that is off by a fraction of a
cent must fail, not round away.
"""

import csv
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest

TODAY = date.today()
THIS_MONTH_START = TODAY.replace(day=1)
LAST_MONTH_END = THIS_MONTH_START - timedelta(days=1)
LAST_MONTH_START = LAST_MONTH_END.replace(day=1)


def key(day):
    return f"{day.year:04d}-{day.month:02d}"


def money(value):
    return Decimal(str(value))


def budget(client, headers, category="Dining", amount="100.00", month=TODAY, **extra):
    response = client.post(
        "/budgets",
        headers=headers,
        json={"category": category, "amount": amount, "month": key(month), **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def spend(client, headers, amount, category="Dining", on=TODAY, type="EXPENSE", **extra):
    response = client.post(
        "/transactions",
        headers=headers,
        json={"type": type, "amount": amount, "category": category,
              "occurred_on": str(on), **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def numbers(client, headers, budget_id):
    """(spent, remaining, percent, status) as the API reports them."""
    b = client.get(f"/budgets/{budget_id}", headers=headers).json()
    return (
        money(b["spent_amount"]),
        money(b["remaining_amount"]),
        money(b["spent_percent"]),
        b["alert_status"],
    )


def D(*values):
    return tuple(Decimal(v) for v in values)


# --------------------------------------------------------------- budgets

def test_spent_is_this_categorys_expenses_inside_the_month(client, signed_in):
    dining = budget(client, signed_in, amount="150.00")
    for _ in range(3):
        spend(client, signed_in, "33.33")
    spend(client, signed_in, "40.00", category="Groceries")      # other category
    spend(client, signed_in, "25.00", on=LAST_MONTH_END)         # other month

    # 99.99 of 150.00 is 66.66%, shown to one decimal place.
    assert numbers(client, signed_in, dining) == (*D("99.99", "50.01", "66.7"), "OK")


def test_income_never_counts_as_spending(client, signed_in):
    # "Other" is both an expense and an income category.
    other = budget(client, signed_in, category="Other", amount="100.00")
    spend(client, signed_in, "500.00", category="Other", type="INCOME")
    spend(client, signed_in, "20.00", category="Other")

    assert numbers(client, signed_in, other) == (*D("20.00", "80.00", "20.0"), "OK")


def test_the_first_and_last_day_of_the_month_both_count(client, signed_in):
    last_month = budget(client, signed_in, month=LAST_MONTH_START)
    spend(client, signed_in, "10.00", on=LAST_MONTH_START)                       # counts
    spend(client, signed_in, "20.00", on=LAST_MONTH_END)                         # counts
    spend(client, signed_in, "40.00", on=THIS_MONTH_START)                       # next month
    spend(client, signed_in, "80.00", on=LAST_MONTH_START - timedelta(days=1))   # month before

    assert numbers(client, signed_in, last_month) == (*D("30.00", "70.00", "30.0"), "OK")


def test_editing_and_deleting_an_expense_moves_the_total(client, signed_in):
    dining = budget(client, signed_in)
    a = spend(client, signed_in, "30.00")
    b = spend(client, signed_in, "20.00")
    assert numbers(client, signed_in, dining)[:2] == D("50.00", "50.00")

    client.patch(f"/transactions/{a}", headers=signed_in, json={"amount": "45.00"})
    assert numbers(client, signed_in, dining)[:2] == D("65.00", "35.00")

    client.patch(f"/transactions/{b}", headers=signed_in, json={"category": "Groceries"})
    assert numbers(client, signed_in, dining)[:2] == D("45.00", "55.00")

    client.delete(f"/transactions/{a}", headers=signed_in)
    assert numbers(client, signed_in, dining) == (*D("0.00", "100.00", "0.0"), "OK")


def test_thirty_dimes_reach_exactly_three_dollars(client, signed_in):
    # 0.1 added thirty times is not 3.0 in floating point. Money is NUMERIC,
    # so it is exactly the limit: EXCEEDED, nothing left.
    small = budget(client, signed_in, amount="3.00")
    for _ in range(30):
        spend(client, signed_in, "0.10")

    assert numbers(client, signed_in, small) == (*D("3.00", "0.00", "100.0"), "EXCEEDED")


def test_another_users_spending_never_counts(client, signed_in, second_user):
    mine = budget(client, signed_in)
    spend(client, second_user, "60.00")

    assert numbers(client, signed_in, mine) == (*D("0.00", "100.00", "0.0"), "OK")


def test_the_list_and_the_single_budget_agree(client, signed_in):
    dining = budget(client, signed_in)
    budget(client, signed_in, category="Groceries", amount="300.00")
    spend(client, signed_in, "12.34")
    spend(client, signed_in, "56.78", category="Groceries")

    listed = {b["id"]: b for b in client.get("/budgets", headers=signed_in).json()}

    for budget_id, row in listed.items():
        one = client.get(f"/budgets/{budget_id}", headers=signed_in).json()
        for field in ("spent_amount", "remaining_amount", "spent_percent", "alert_status"):
            assert one[field] == row[field], (field, budget_id)
    assert money(listed[dining]["spent_amount"]) == Decimal("12.34")


# -------------------------------------------------------------- warnings

@pytest.mark.parametrize(
    ("spent", "expected"),
    [
        ("80.00", ("80.00", "20.00", "80.0", "WARNING")),     # exactly 80%
        ("100.00", ("100.00", "0.00", "100.0", "EXCEEDED")),  # exactly 100%
        ("120.00", ("120.00", "-20.00", "120.0", "EXCEEDED")),
    ],
    ids=["exactly 80%", "exactly 100%", "over"],
)
def test_a_warning_carries_the_exact_numbers(client, signed_in, spent, expected):
    dining = budget(client, signed_in, alert_threshold_percent=80)
    spend(client, signed_in, spent)

    [warning] = client.get("/budgets/warnings", headers=signed_in).json()

    assert warning["id"] == dining
    assert (
        money(warning["spent_amount"]),
        money(warning["remaining_amount"]),
        money(warning["spent_percent"]),
        warning["alert_status"],
    ) == (*D(*expected[:3]), expected[3])
    # The warnings list and the budget itself never disagree.
    assert numbers(client, signed_in, dining) == (*D(*expected[:3]), expected[3])


def test_exactly_80_percent_made_of_odd_cents_is_a_warning(client, signed_in):
    budget(client, signed_in, alert_threshold_percent=80)
    for amount in ("26.66", "26.67", "26.67"):   # 80.00 exactly
        spend(client, signed_in, amount)

    [warning] = client.get("/budgets/warnings", headers=signed_in).json()

    assert money(warning["spent_amount"]) == Decimal("80.00")
    assert warning["alert_status"] == "WARNING"


def test_one_cent_short_of_80_percent_is_not_in_the_list(client, signed_in):
    budget(client, signed_in, alert_threshold_percent=80)
    for amount in ("26.66", "26.66", "26.67"):   # 79.99
        spend(client, signed_in, amount)

    assert client.get("/budgets/warnings", headers=signed_in).json() == []


# ---------------------------------------------------------------- export

def read_csv(response):
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))


@pytest.fixture
def history(client, signed_in):
    """A month of income, spending and a goal contribution, with awkward
    amounts: a dime, a large salary, and cents that do not add up in
    floating point."""
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Emergency fund", "target_amount": "1000.00",
              "target_date": str(TODAY.replace(year=TODAY.year + 1))},
    ).json()["id"]

    spend(client, signed_in, "12345678.91", category="Salary", type="INCOME",
          on=LAST_MONTH_END, payment_method="Deposit")
    spend(client, signed_in, "0.10", on=LAST_MONTH_START, note="Gum")
    spend(client, signed_in, "33.33", on=THIS_MONTH_START, payment_method="Card")
    spend(client, signed_in, "33.33", note="Lunch, with a comma")
    spend(client, signed_in, "33.34", category="Groceries")
    spend(client, signed_in, "250.00", category="Savings", savings_goal_id=goal)
    return signed_in


FILTERS = [
    {},
    {"type": "EXPENSE"},
    {"type": "INCOME"},
    {"category": "Dining"},
    {"start_date": str(THIS_MONTH_START)},
    {"category": "Dining", "start_date": str(LAST_MONTH_START), "end_date": str(LAST_MONTH_END)},
]


@pytest.mark.parametrize("filters", FILTERS, ids=lambda f: ",".join(f) or "no filters")
def test_the_files_total_is_the_lists_total(client, history, filters):
    listed = client.get("/transactions", headers=history, params=filters).json()
    exported = read_csv(client.get("/transactions/export", headers=history, params=filters))

    assert len(exported) == len(listed)
    assert sum(Decimal(row["amount"]) for row in exported) == sum(
        money(t["amount"]) for t in listed
    )


def test_every_column_matches_the_list(client, history):
    listed = client.get("/transactions", headers=history).json()
    goals = {g["id"]: g["name"] for g in client.get("/saving-goals", headers=history).json()}
    exported = read_csv(client.get("/transactions/export", headers=history))

    assert exported == [
        {
            "date": t["occurred_on"],
            "type": t["type"],
            "category": t["category"],
            "amount": f"{money(t['amount']):.2f}",
            "payment_method": t["payment_method"] or "",
            "saving_goal": goals.get(t["savings_goal_id"], ""),
            "note": t["note"] or "",
        }
        for t in listed
    ]


def test_amounts_are_written_exactly(client, history):
    amounts = sorted(row["amount"] for row in read_csv(
        client.get("/transactions/export", headers=history)
    ))

    # Two decimals always; no rounding, no 1.2345678912E7.
    assert amounts == sorted(
        ["12345678.91", "0.10", "33.33", "33.33", "33.34", "250.00"]
    )


def test_a_months_dining_export_adds_up_to_the_dining_budget(client, history):
    # The same question asked two ways: "what did I spend on Dining this
    # month" from the budget, and from the downloaded file.
    dining = budget(client, history)
    exported = read_csv(client.get(
        "/transactions/export",
        headers=history,
        params={"type": "EXPENSE", "category": "Dining",
                "start_date": str(THIS_MONTH_START), "end_date": str(TODAY)},
    ))

    total = sum(Decimal(row["amount"]) for row in exported)

    assert total == Decimal("66.66")
    assert numbers(client, history, dining)[0] == total
