"""MS-101: GET /alerts, what needs the user's attention right now.

Each kind is tested on its boundary: exactly the threshold, exactly today,
day 6 against day 7 of the month. Every test signs up a fresh account, so it
sees only what it created. The `today` query parameter lets a test look at
the account from another day without waiting for that day to come.

Two users side by side are in test_two_users.py. "Needs a login" is checked
for every route, this one included, by test_every_route_needs_login.py.
"""

from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.database import SessionLocal

TODAY = date.today()
THIS_MONTH = f"{TODAY.year:04d}-{TODAY.month:02d}"

# The 1st of last month: a whole month in the past, so transactions can be
# dated on any of its days without being "in the future".
LAST_MONTH = (TODAY.replace(day=1) - timedelta(days=1)).replace(day=1)


def post(client, headers, path, body):
    response = client.post(path, headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def alerts(client, headers, today=TODAY):
    response = client.get(f"/alerts?today={today}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def kinds(client, headers, today=TODAY):
    return [a["kind"] for a in alerts(client, headers, today)]


def spend(client, headers, amount, category="Dining", on=TODAY, **fields):
    return post(client, headers, "/transactions", {
        "type": "EXPENSE",
        "amount": amount,
        "category": category,
        "occurred_on": str(on),
        **fields,
    })


def earn(client, headers, amount, on):
    return post(client, headers, "/transactions", {
        "type": "INCOME",
        "amount": amount,
        "category": "Salary",
        "occurred_on": str(on),
    })


def has_a_salary(client, headers):
    """Income this month, so the spending a test records is not also an
    OVERSPENDING alert (from the 7th, spending with no income would be)."""
    earn(client, headers, "5000.00", on=TODAY.replace(day=1))


def budget(client, headers, amount="100.00", category="Dining", **fields):
    return post(client, headers, "/budgets", {
        "category": category,
        "amount": amount,
        "month": THIS_MONTH,
        **fields,
    })


def bill(client, headers, due, **fields):
    return post(client, headers, "/bills", {
        "name": "Phone",
        "amount": "40.00",
        "category": "Utilities",
        "frequency": "MONTHLY",
        "next_due_on": str(due),
        **fields,
    })


def goal(client, headers, target_date, target_amount="1000.00", **fields):
    return post(client, headers, "/saving-goals", {
        "name": "Laptop",
        "target_amount": target_amount,
        "target_date": str(target_date),
        **fields,
    })


def goal_started_on(goal_id):
    """The day the goal was created, as the database counts it."""
    with SessionLocal() as db:
        return db.execute(
            text("SELECT CAST(created_at AS date) FROM savings_goals WHERE id = :id"),
            {"id": goal_id},
        ).scalar_one()


# --- No data, shape, login ------------------------------------------------

def test_a_new_user_has_no_alerts(client, signed_in):
    assert alerts(client, signed_in) == []


def test_today_is_optional(client, signed_in):
    response = client.get("/alerts", headers=signed_in)

    assert response.status_code == 200
    assert response.json() == []


def test_a_badly_written_today_is_refused(client, signed_in):
    assert client.get("/alerts?today=16-11-2026", headers=signed_in).status_code == 422


def test_alerts_need_a_login(client):
    response = client.get("/alerts")

    assert response.status_code == 401


def test_every_alert_has_the_same_fields(client, signed_in):
    bill(client, signed_in, TODAY - timedelta(days=1))

    [alert] = alerts(client, signed_in)

    assert set(alert) == {"key", "kind", "severity", "title", "detail", "link"}
    assert alert["link"] == "/bills"


# --- Budgets ----------------------------------------------------------------

@pytest.mark.parametrize(
    ("spent", "expected"),
    [
        ("79.99", []),               # just under the 80% threshold
        ("80.00", ["BUDGET_NEAR"]),  # exactly the threshold
        ("99.99", ["BUDGET_NEAR"]),
        ("100.00", ["BUDGET_OVER"]),  # exactly the limit
        ("130.00", ["BUDGET_OVER"]),
    ],
)
def test_budget_alerts_start_exactly_at_the_threshold_and_the_limit(
    client, signed_in, spent, expected
):
    has_a_salary(client, signed_in)
    budget(client, signed_in, amount="100.00")
    spend(client, signed_in, spent)

    assert kinds(client, signed_in) == expected


def test_a_budget_uses_its_own_threshold(client, signed_in):
    has_a_salary(client, signed_in)
    budget(client, signed_in, amount="100.00", alert_threshold_percent=50)
    spend(client, signed_in, "50.00")

    [alert] = alerts(client, signed_in)

    assert alert["kind"] == "BUDGET_NEAR"
    assert alert["severity"] == "medium"
    assert alert["link"] == "/budgets"
    assert "$50.00 of your $100.00 Dining budget" in alert["detail"]


def test_an_over_budget_alert_is_high(client, signed_in):
    has_a_salary(client, signed_in)
    made = budget(client, signed_in)
    spend(client, signed_in, "120.00")

    [alert] = alerts(client, signed_in)

    assert alert["key"] == f"budget-over:{made['id']}"
    assert alert["severity"] == "high"


def test_only_budgets_covering_today_count(client, signed_in):
    has_a_salary(client, signed_in)
    budget(client, signed_in)
    spend(client, signed_in, "120.00")

    # The same budget, looked at from next month: no longer current.
    next_month = (TODAY.replace(day=28) + timedelta(days=5)).replace(day=1)

    assert kinds(client, signed_in, today=next_month) == []


# --- Bills ------------------------------------------------------------------

@pytest.mark.parametrize(
    ("days_away", "expected"),
    [
        (-1, ["BILL_OVERDUE"]),   # due yesterday
        (0, ["BILL_DUE_SOON"]),   # due exactly today: not overdue yet
        (3, ["BILL_DUE_SOON"]),   # exactly remind_days_before (3) away
        (4, []),                  # one day further than that
    ],
)
def test_bill_alerts_on_their_boundaries(client, signed_in, days_away, expected):
    bill(client, signed_in, TODAY + timedelta(days=days_away), remind_days_before=3)

    assert kinds(client, signed_in) == expected


def test_a_bill_with_no_reminder_window_is_only_due_on_its_day(client, signed_in):
    bill(client, signed_in, TODAY + timedelta(days=1), remind_days_before=0)

    assert kinds(client, signed_in) == []
    assert kinds(client, signed_in, today=TODAY + timedelta(days=1)) == ["BILL_DUE_SOON"]


def test_a_paused_bill_never_alerts(client, signed_in):
    bill(client, signed_in, TODAY - timedelta(days=5), active=False)

    assert alerts(client, signed_in) == []


def test_bill_alerts_say_when_and_how_much(client, signed_in):
    made = bill(client, signed_in, TODAY - timedelta(days=2))

    [alert] = alerts(client, signed_in)

    assert alert["key"] == f"bill-overdue:{made['id']}:{TODAY - timedelta(days=2)}"
    assert alert["severity"] == "high"
    assert alert["title"] == "Phone is overdue"
    assert "($40.00)" in alert["detail"]
    assert "2 days ago" in alert["detail"]


def test_paying_a_bill_clears_its_alert(client, signed_in):
    has_a_salary(client, signed_in)
    made = bill(client, signed_in, TODAY - timedelta(days=1))
    assert kinds(client, signed_in) == ["BILL_OVERDUE"]

    client.post(f"/bills/{made['id']}/pay", headers=signed_in)

    assert kinds(client, signed_in) == []


# --- Overspending -----------------------------------------------------------

def test_overspending_waits_until_the_7th(client, signed_in):
    earn(client, signed_in, "100.00", on=LAST_MONTH)
    spend(client, signed_in, "150.00", on=LAST_MONTH.replace(day=2))

    assert kinds(client, signed_in, today=LAST_MONTH.replace(day=6)) == []
    assert kinds(client, signed_in, today=LAST_MONTH.replace(day=7)) == ["OVERSPENDING"]


def test_spending_exactly_what_was_earned_is_not_overspending(client, signed_in):
    earn(client, signed_in, "100.00", on=LAST_MONTH)
    spend(client, signed_in, "100.00", on=LAST_MONTH.replace(day=2))

    assert kinds(client, signed_in, today=LAST_MONTH.replace(day=10)) == []


def test_overspending_only_counts_the_month_of_today(client, signed_in):
    # Last month was over; looked at from this month's 7th or later it is
    # a new month with nothing in it yet.
    spend(client, signed_in, "50.00", on=LAST_MONTH.replace(day=2))
    later = TODAY.replace(day=max(TODAY.day, 7))

    assert kinds(client, signed_in, today=later) == []


def test_the_overspending_alert(client, signed_in):
    earn(client, signed_in, "100.00", on=LAST_MONTH)
    spend(client, signed_in, "150.00", on=LAST_MONTH.replace(day=2))

    [alert] = alerts(client, signed_in, today=LAST_MONTH.replace(day=7))

    assert alert["key"] == f"overspending:{LAST_MONTH:%Y-%m}"
    assert alert["severity"] == "high"
    assert alert["link"] == "/transactions"
    assert "spent $150.00 and earned $100.00" in alert["detail"]
    assert "$50.00 more out than in" in alert["detail"]


# --- Goals: deadline --------------------------------------------------------

@pytest.mark.parametrize(
    ("days_left", "expected"),
    [
        (30, ["GOAL_DEADLINE_SOON"]),  # exactly 30 days away
        (31, []),
    ],
)
def test_goal_deadline_is_within_30_days(client, signed_in, days_left, expected):
    goal(client, signed_in, TODAY + timedelta(days=days_left))

    assert kinds(client, signed_in) == expected


def test_goal_deadline_counts_the_target_day_itself(client, signed_in):
    target = TODAY + timedelta(days=30)
    made = goal(client, signed_in, target)

    found = alerts(client, signed_in, today=target)

    assert found[0]["kind"] == "GOAL_DEADLINE_SOON"
    assert found[0]["key"] == f"goal-deadline:{made['id']}"
    assert found[0]["title"] == "Laptop target date is today"


def test_a_fully_saved_goal_has_no_deadline_alert(client, signed_in):
    has_a_salary(client, signed_in)
    made = goal(client, signed_in, TODAY + timedelta(days=10), target_amount="100.00")
    spend(client, signed_in, "100.00", category="Savings", savings_goal_id=made["id"])

    assert alerts(client, signed_in) == []


def test_only_active_goals_alert(client, signed_in):
    made = goal(client, signed_in, TODAY + timedelta(days=10))
    client.patch(f"/saving-goals/{made['id']}", headers=signed_in, json={"status": "PAUSED"})

    assert alerts(client, signed_in) == []


# --- Goals: pace ------------------------------------------------------------

# A goal 100 days long, so one day of time is exactly one percent.
@pytest.mark.parametrize(
    ("saved", "days_passed", "expected"),
    [
        ("0.00", 10, []),                     # 0 + 10 = 10, not below 10% passed
        ("0.00", 11, ["GOAL_BEHIND_PACE"]),   # 0 + 10 is below 11%
        ("200.00", 30, []),                   # 20 + 10 = 30, not below 30%
        ("200.00", 31, ["GOAL_BEHIND_PACE"]),
    ],
)
def test_goal_behind_pace_by_more_than_10_points(
    client, signed_in, saved, days_passed, expected
):
    made = goal(client, signed_in, TODAY + timedelta(days=100))
    started = goal_started_on(made["id"])
    if saved != "0.00":
        has_a_salary(client, signed_in)
        spend(client, signed_in, saved, category="Savings", savings_goal_id=made["id"])

    # Measured from the goal's own start, so the test holds even if the
    # database's date differs from this machine's.
    day = started + timedelta(days=days_passed)

    assert kinds(client, signed_in, today=day) == expected


def test_the_goal_behind_pace_alert(client, signed_in):
    made = goal(client, signed_in, TODAY + timedelta(days=100))
    started = goal_started_on(made["id"])

    [alert] = alerts(client, signed_in, today=started + timedelta(days=50))

    assert alert["key"] == f"goal-behind:{made['id']}"
    assert alert["severity"] == "low"
    assert alert["link"] == "/goals"
    assert alert["detail"].startswith("50% of the time")


# --- Order and keys ---------------------------------------------------------

def start_goal_on(goal_id, day):
    """Pretends the goal was created on `day` (only in the local test
    database), so it can already be partway through its time."""
    with SessionLocal() as db:
        db.execute(
            text("UPDATE savings_goals SET created_at = :day WHERE id = :id"),
            {"day": day, "id": goal_id},
        )
        db.commit()


def make_one_of_most_kinds(client, headers):
    has_a_salary(client, headers)
    budget(client, headers, category="Dining")
    spend(client, headers, "90.00", category="Dining")        # BUDGET_NEAR
    budget(client, headers, category="Transport")
    spend(client, headers, "150.00", category="Transport")    # BUDGET_OVER
    bill(client, headers, TODAY + timedelta(days=1), name="Gym")   # BILL_DUE_SOON
    bill(client, headers, TODAY - timedelta(days=1), name="Rent")  # BILL_OVERDUE
    # Started 15 days ago, due in 5: 75% of its time has passed with nothing
    # saved, so GOAL_DEADLINE_SOON and GOAL_BEHIND_PACE.
    made = goal(client, headers, TODAY + timedelta(days=5))
    start_goal_on(made["id"], TODAY - timedelta(days=15))


def test_alerts_come_high_then_medium_then_low(client, signed_in):
    make_one_of_most_kinds(client, signed_in)

    found = alerts(client, signed_in)

    severities = [a["severity"] for a in found]
    assert severities == sorted(severities, key=["high", "medium", "low"].index)
    assert [a["kind"] for a in found] == [
        "BUDGET_OVER",
        "BILL_OVERDUE",
        "BUDGET_NEAR",
        "BILL_DUE_SOON",
        "GOAL_DEADLINE_SOON",
        "GOAL_BEHIND_PACE",
    ]


def test_keys_are_the_same_on_every_request(client, signed_in):
    make_one_of_most_kinds(client, signed_in)

    first = [a["key"] for a in alerts(client, signed_in)]
    second = [a["key"] for a in alerts(client, signed_in)]

    assert first == second
    assert len(set(first)) == len(first)


def test_a_bill_key_changes_when_the_bill_moves_to_its_next_date(client, signed_in):
    # So dismissing this month's reminder does not hide next month's.
    made = bill(client, signed_in, TODAY, frequency="WEEKLY")
    [before] = alerts(client, signed_in)

    client.post(f"/bills/{made['id']}/skip", headers=signed_in)
    [after] = alerts(client, signed_in, today=TODAY + timedelta(days=7))

    assert before["key"] == f"bill-due:{made['id']}:{TODAY}"
    assert after["key"] == f"bill-due:{made['id']}:{TODAY + timedelta(days=7)}"
