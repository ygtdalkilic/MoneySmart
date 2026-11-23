"""MS-110: saving money is not spending, on every screen.

One story, checked against every route that adds money up: someone earns
$1,000, spends $300 on groceries and moves $900 into a savings goal. They
spent $300 and saved $900. Before the shared rule in app/money_rules.py the
dashboard, the reports and the alerts all said they had spent $1,200.

Also MS-112 (the budget summary) and MS-113 (the transaction totals), which
are built on the same rule.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

TODAY = date.today()
MONTH_START = TODAY.replace(day=1)
MONTH = f"{TODAY.year:04d}-{TODAY.month:02d}"
# Alerts and the summary take the day to measure from, so the tests do not
# depend on which day of the month they happen to run.
LATE_IN_MONTH = {"today": str(TODAY)}


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def add(client, headers, **fields):
    body = {"type": "EXPENSE", "category": "Groceries", "occurred_on": str(MONTH_START)}
    body.update(fields)
    response = client.post("/transactions", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def add_goal(client, headers, name="Trip", target="5000"):
    response = client.post(
        "/saving-goals",
        headers=headers,
        json={
            "name": name,
            "target_amount": target,
            "target_date": str(TODAY + timedelta(days=200)),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def saver(client, signed_in):
    """Earns 1,000, spends 300, saves 900 (700 toward a goal, 200 without)."""
    goal = add_goal(client, signed_in)
    add(client, signed_in, type="INCOME", category="Salary", amount="1000")
    add(client, signed_in, amount="300")
    add(client, signed_in, category="Savings", amount="700", savings_goal_id=goal["id"])
    # Savings with no goal is still saving.
    add(client, signed_in, category="Savings", amount="200")
    return signed_in


def test_the_report_separates_spending_from_saving(client, saver):
    report = client.get(
        "/reports",
        headers=saver,
        params={"start_date": str(MONTH_START), "end_date": str(TODAY)},
    ).json()

    totals = {key: money(value) for key, value in report["totals"].items()}
    assert totals == {
        "income": Decimal("1000.00"),
        "spending": Decimal("300.00"),
        "saved": Decimal("900.00"),
        "net": Decimal("-200.00"),
    }

    by_category = {row["category"]: row for row in report["categories"]}
    assert money(by_category["Savings"]["saved"]) == Decimal("900.00")
    assert money(by_category["Savings"]["spending"]) == Decimal("0.00")
    assert money(by_category["Groceries"]["spending"]) == Decimal("300.00")

    assert money(report["trend"][0]["saved"]) == Decimal("900.00")


def test_saving_does_not_raise_the_overspending_alert(client, saver):
    alerts = client.get(
        "/alerts", headers=saver, params={"today": str(MONTH_START.replace(day=20))}
    ).json()

    assert "OVERSPENDING" not in [alert["kind"] for alert in alerts]


def test_real_overspending_still_raises_the_alert(client, signed_in):
    add(client, signed_in, type="INCOME", category="Salary", amount="100")
    add(client, signed_in, amount="150")

    alerts = client.get(
        "/alerts", headers=signed_in, params={"today": str(MONTH_START.replace(day=20))}
    ).json()

    overspending = [alert for alert in alerts if alert["kind"] == "OVERSPENDING"]
    assert len(overspending) == 1
    assert "$150.00" in overspending[0]["detail"]


def test_the_spending_summary_leaves_savings_out(client, saver):
    summary = client.get("/spending-summary", headers=saver, params=LATE_IN_MONTH).json()

    assert money(summary["current_month"]) == Decimal("300.00")


def test_the_spending_summary_uses_the_day_the_screen_sends(client, signed_in):
    last_month_day = MONTH_START - timedelta(days=3)
    add(client, signed_in, amount="40", occurred_on=str(last_month_day))

    # Seen from last month, the $40 is "this month"; seen from today, it is
    # "last month".
    then = client.get(
        "/spending-summary", headers=signed_in, params={"today": str(last_month_day)}
    ).json()
    now = client.get(
        "/spending-summary", headers=signed_in, params={"today": str(TODAY)}
    ).json()

    assert money(then["current_month"]) == Decimal("40.00")
    assert money(now["previous_month"]) == Decimal("40.00")


# --- GET /transactions/summary (MS-113) -------------------------------------


def test_the_transaction_totals_cover_every_row_not_one_page(client, signed_in):
    for _ in range(7):
        add(client, signed_in, amount="10")

    page = client.get("/transactions", headers=signed_in, params={"limit": 3}).json()
    summary = client.get("/transactions/summary", headers=signed_in).json()

    assert len(page) == 3
    assert summary["count"] == 7
    assert money(summary["spending"]) == Decimal("70.00")


def test_the_transaction_totals_follow_the_same_filters_as_the_list(client, saver):
    def both(**params):
        rows = client.get("/transactions", headers=saver, params=params).json()
        totals = client.get("/transactions/summary", headers=saver, params=params).json()
        return rows, totals

    for params in (
        {},
        {"type": "EXPENSE"},
        {"category": "savings"},
        {"q": "grocer"},
        {"start_date": str(TODAY + timedelta(days=1))},
    ):
        rows, totals = both(**params)
        assert totals["count"] == len(rows), params
        income = sum(money(r["amount"]) for r in rows if r["type"] == "INCOME")
        out = sum(money(r["amount"]) for r in rows if r["type"] == "EXPENSE")
        assert money(totals["income"]) == income, params
        assert money(totals["spending"]) + money(totals["saved"]) == out, params
        assert money(totals["net"]) == income - out, params


def test_the_transaction_totals_are_only_the_callers(client, saver, second_user):
    summary = client.get("/transactions/summary", headers=second_user).json()

    assert summary == {"count": 0, "income": 0, "spending": 0, "saved": 0, "net": 0}


def test_summary_refuses_dates_the_wrong_way_round(client, signed_in):
    response = client.get(
        "/transactions/summary",
        headers=signed_in,
        params={"start_date": "2026-05-02", "end_date": "2026-05-01"},
    )

    assert response.status_code == 400


def test_the_list_can_show_one_goals_contributions(client, signed_in, second_user):
    goal = add_goal(client, signed_in)
    other = add_goal(client, signed_in, name="Laptop")
    add(client, signed_in, category="Savings", amount="25", savings_goal_id=goal["id"])
    add(client, signed_in, category="Savings", amount="60", savings_goal_id=other["id"])

    mine = client.get(
        "/transactions", headers=signed_in, params={"savings_goal_id": goal["id"]}
    ).json()
    theirs = client.get(
        "/transactions", headers=second_user, params={"savings_goal_id": goal["id"]}
    ).json()

    assert [money(row["amount"]) for row in mine] == [Decimal("25.00")]
    # Someone else's goal id matches nothing; it does not leak the rows.
    assert theirs == []


# --- GET /budgets/summary (MS-112) ------------------------------------------


def budget(client, headers, category, amount, month=MONTH):
    response = client.post(
        "/budgets",
        headers=headers,
        json={"category": category, "amount": amount, "month": month},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_the_budget_summary_shows_what_budgets_hide(client, saver):
    budget(client, saver, "Dining", "200")
    add(client, saver, category="Dining", amount="50")
    # Rent has no budget. It used to vanish from "left to spend".
    add(client, saver, category="Rent", amount="1200")

    summary = client.get("/budgets/summary", headers=saver, params={"month": MONTH}).json()

    assert summary["month"] == MONTH
    assert summary["budget_count"] == 1
    assert money(summary["limit"]) == Decimal("200.00")
    assert money(summary["spent"]) == Decimal("50.00")
    assert money(summary["remaining"]) == Decimal("150.00")
    # Groceries 300 + Rent 1,200. Savings is not spending, so it is not here.
    assert money(summary["unbudgeted_spent"]) == Decimal("1500.00")
    assert money(summary["income"]) == Decimal("1000.00")
    assert money(summary["spending"]) == Decimal("1550.00")
    assert money(summary["saved"]) == Decimal("900.00")


def test_the_budget_summary_shows_being_over_instead_of_hiding_it(client, signed_in):
    budget(client, signed_in, "Dining", "100")
    budget(client, signed_in, "Transport", "100")
    add(client, signed_in, category="Dining", amount="180")
    add(client, signed_in, category="Transport", amount="85")

    summary = client.get("/budgets/summary", headers=signed_in).json()

    assert money(summary["remaining"]) == Decimal("-65.00")
    assert summary["over_count"] == 1
    assert summary["near_count"] == 1


def test_the_budget_summary_of_a_new_account_is_all_zeros(client, signed_in):
    summary = client.get("/budgets/summary", headers=signed_in).json()

    assert summary["budget_count"] == 0
    for field in ("limit", "spent", "remaining", "unbudgeted_spent", "income", "spending", "saved", "net"):
        assert money(summary[field]) == Decimal("0.00"), field


def test_the_budget_summary_is_only_the_callers(client, saver, second_user):
    budget(client, saver, "Dining", "200")

    summary = client.get("/budgets/summary", headers=second_user).json()

    assert summary["budget_count"] == 0
    assert money(summary["income"]) == Decimal("0.00")


def test_the_budget_summary_refuses_a_month_that_is_not_a_month(client, signed_in):
    response = client.get("/budgets/summary", headers=signed_in, params={"month": "Nov"})

    assert response.status_code == 400


def test_budgets_can_be_listed_for_one_month(client, signed_in):
    last = MONTH_START - timedelta(days=1)
    last_month = f"{last.year:04d}-{last.month:02d}"
    budget(client, signed_in, "Dining", "200")
    budget(client, signed_in, "Dining", "150", month=last_month)

    rows = client.get("/budgets", headers=signed_in, params={"month": last_month}).json()

    assert [row["month"] for row in rows] == [last_month]


@pytest.mark.parametrize("years_away", [-30, 30])
def test_a_budget_decades_away_is_a_typo(client, signed_in, years_away):
    response = client.post(
        "/budgets",
        headers=signed_in,
        json={"category": "Rent", "amount": "100", "month": f"{TODAY.year + years_away}-01"},
    )

    assert response.status_code == 400
    assert "too far away" in response.json()["detail"]
