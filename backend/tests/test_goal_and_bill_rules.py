"""Goals and bills behave like the money they describe.

MS-115  a goal is only "achieved" once the target is saved; names are tidied
        and a second goal with the same name says so
MS-116  money put toward a goal is always in the Savings category
MS-117  a bill remembers its payments: one payment catches a late bill up,
        and deleting the payment undoes it
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.bills import next_due_date

TODAY = date.today()


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def add_goal(client, headers, name="Trip", target="500"):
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


def contribute(client, headers, goal_id, amount, category="Savings"):
    return client.post(
        "/transactions",
        headers=headers,
        json={
            "type": "EXPENSE",
            "amount": amount,
            "category": category,
            "occurred_on": str(TODAY),
            "savings_goal_id": goal_id,
        },
    )


def add_bill(client, headers, **fields):
    body = {
        "name": "Phone",
        "amount": "50",
        "category": "Utilities",
        "frequency": "MONTHLY",
        "next_due_on": str(TODAY),
    }
    body.update(fields)
    response = client.post("/bills", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


# --- MS-116: goal contributions are Savings ---------------------------------


def test_a_dining_expense_cannot_be_put_toward_a_goal(client, signed_in):
    goal = add_goal(client, signed_in)

    response = contribute(client, signed_in, goal["id"], "90", category="Dining")

    assert response.status_code == 400
    assert "Savings category" in response.json()["detail"]


def test_a_contribution_cannot_be_moved_out_of_savings(client, signed_in):
    goal = add_goal(client, signed_in)
    saved = contribute(client, signed_in, goal["id"], "90").json()

    response = client.patch(
        f"/transactions/{saved['id']}", headers=signed_in, json={"category": "Dining"}
    )

    assert response.status_code == 400


def test_unlinking_the_goal_and_changing_category_together_is_fine(client, signed_in):
    goal = add_goal(client, signed_in)
    saved = contribute(client, signed_in, goal["id"], "90").json()

    response = client.patch(
        f"/transactions/{saved['id']}",
        headers=signed_in,
        json={"category": "Dining", "savings_goal_id": None},
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Dining"


def test_a_bill_that_pays_into_a_goal_must_be_savings(client, signed_in):
    goal = add_goal(client, signed_in)

    refused = client.post(
        "/bills",
        headers=signed_in,
        json={
            "name": "Auto-save",
            "amount": "50",
            "category": "Utilities",
            "frequency": "MONTHLY",
            "next_due_on": str(TODAY),
            "savings_goal_id": goal["id"],
        },
    )
    accepted = add_bill(
        client, signed_in, name="Auto-save", category="Savings", savings_goal_id=goal["id"]
    )

    assert refused.status_code == 400
    assert accepted["savings_goal_id"] == goal["id"]


def test_the_database_itself_refuses_a_non_savings_contribution(client, signed_in):
    # The rule also lives in the table (change 004), for anything that gets
    # past the API. Checked by trying the insert directly.
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    from app.database import SessionLocal

    goal = add_goal(client, signed_in)
    db = SessionLocal()
    try:
        with pytest.raises(IntegrityError):
            db.execute(
                text("""
                    INSERT INTO transactions
                        (user_id, type, amount, category, occurred_on, savings_goal_id)
                    VALUES
                        (:user_id, 'EXPENSE', 5, 'Dining', CURRENT_DATE, :goal_id)
                """),
                {"user_id": goal["user_id"], "goal_id": goal["id"]},
            )
    finally:
        db.rollback()
        db.close()


# --- MS-115: goals -----------------------------------------------------------


def test_a_goal_cannot_be_marked_achieved_before_it_is(client, signed_in):
    goal = add_goal(client, signed_in, target="500")
    contribute(client, signed_in, goal["id"], "499.99")

    early = client.patch(
        f"/saving-goals/{goal['id']}", headers=signed_in, json={"status": "ACHIEVED"}
    )
    contribute(client, signed_in, goal["id"], "0.01")
    on_time = client.patch(
        f"/saving-goals/{goal['id']}", headers=signed_in, json={"status": "ACHIEVED"}
    )

    assert early.status_code == 400
    assert "$499.99 of $500.00" in early.json()["detail"]
    assert on_time.status_code == 200
    assert on_time.json()["status"] == "ACHIEVED"
    assert on_time.json()["achieved_at"] is not None


def test_an_unknown_status_is_refused(client, signed_in):
    goal = add_goal(client, signed_in)

    response = client.patch(
        f"/saving-goals/{goal['id']}", headers=signed_in, json={"status": "DONE"}
    )

    assert response.status_code == 422


def test_saving_past_the_target_leaves_nothing_remaining(client, signed_in):
    goal = add_goal(client, signed_in, target="500")
    contribute(client, signed_in, goal["id"], "900")

    after = client.get(f"/saving-goals/{goal['id']}", headers=signed_in).json()

    assert money(after["saved_amount"]) == Decimal("900.00")
    assert money(after["remaining_amount"]) == Decimal("0.00")
    assert money(after["progress_percent"]) == Decimal("100.00")


def test_create_and_update_reply_with_progress_like_get(client, signed_in):
    created = add_goal(client, signed_in)
    contribute(client, signed_in, created["id"], "100")

    updated = client.patch(
        f"/saving-goals/{created['id']}", headers=signed_in, json={"note": "  for July  "}
    ).json()
    fetched = client.get(f"/saving-goals/{created['id']}", headers=signed_in).json()

    assert money(created["saved_amount"]) == Decimal("0.00")
    assert updated["note"] == "for July"
    assert updated.keys() == fetched.keys()
    assert money(updated["saved_amount"]) == Decimal("100.00")


def test_goal_names_are_tidied_and_blank_ones_refused(client, signed_in):
    tidy = add_goal(client, signed_in, name="  New   Laptop ")
    blank = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "   ", "target_amount": "5", "target_date": str(TODAY + timedelta(days=5))},
    )

    assert tidy["name"] == "New Laptop"
    assert blank.status_code == 422


def test_a_second_goal_with_the_same_name_says_so(client, signed_in):
    add_goal(client, signed_in, name="Trip")

    response = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": " Trip ", "target_amount": "5", "target_date": str(TODAY + timedelta(days=5))},
    )

    assert response.status_code == 409
    assert "already have a saving goal" in response.json()["detail"]


def test_someone_elses_goal_cannot_be_updated(client, signed_in, second_user):
    goal = add_goal(client, signed_in)

    response = client.patch(
        f"/saving-goals/{goal['id']}", headers=second_user, json={"name": "Mine now"}
    )

    assert response.status_code == 404


# --- MS-117: bill payments ---------------------------------------------------


def test_one_payment_catches_up_a_bill_that_is_months_behind(client, signed_in):
    due = TODAY - timedelta(days=95)
    bill = add_bill(client, signed_in, next_due_on=str(due))

    paid = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    # The date keeps moving until it is no longer before the day it was paid.
    expected = due
    while expected < TODAY or expected == due:
        expected = next_due_date(expected, "MONTHLY")
    assert paid["bill"]["next_due_on"] == str(expected)
    assert paid["bill"]["status"] != "OVERDUE"

    # One payment, one transaction.
    rows = client.get("/transactions", headers=signed_in).json()
    assert len(rows) == 1


@pytest.mark.parametrize("frequency", ["WEEKLY", "MONTHLY", "YEARLY"])
def test_paying_on_time_moves_exactly_one_period(client, signed_in, frequency):
    bill = add_bill(client, signed_in, frequency=frequency, next_due_on=str(TODAY))

    paid = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    assert paid["bill"]["next_due_on"] == str(next_due_date(TODAY, frequency))


def test_paying_early_moves_exactly_one_period(client, signed_in):
    due = TODAY + timedelta(days=4)
    bill = add_bill(client, signed_in, next_due_on=str(due))

    paid = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    assert paid["bill"]["next_due_on"] == str(next_due_date(due, "MONTHLY"))


def test_skip_still_moves_one_period_even_when_late(client, signed_in):
    due = TODAY - timedelta(days=95)
    bill = add_bill(client, signed_in, next_due_on=str(due))

    skipped = client.post(f"/bills/{bill['id']}/skip", headers=signed_in).json()

    assert skipped["next_due_on"] == str(next_due_date(due, "MONTHLY"))


def test_a_bill_shows_its_last_payment(client, signed_in):
    bill = add_bill(client, signed_in)
    assert bill["last_payment_id"] is None

    paid = client.post(
        f"/bills/{bill['id']}/pay", headers=signed_in, json={"amount": "55.25"}
    ).json()
    listed = client.get("/bills", headers=signed_in).json()[0]

    assert paid["transaction"]["bill_id"] == bill["id"]
    assert paid["transaction"]["bill_due_on"] == str(TODAY)
    assert listed["last_payment_id"] == paid["transaction"]["id"]
    assert listed["last_paid_on"] == str(TODAY)
    assert money(listed["last_paid_amount"]) == Decimal("55.25")


def test_deleting_the_payment_puts_the_bill_back(client, signed_in):
    due = TODAY - timedelta(days=95)
    bill = add_bill(client, signed_in, next_due_on=str(due))
    paid = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    deleted = client.delete(
        f"/transactions/{paid['transaction']['id']}", headers=signed_in
    )
    after = client.get(f"/bills/{bill['id']}", headers=signed_in).json()

    assert deleted.status_code == 204
    # Exactly the date it had, however many periods the payment moved it.
    assert after["next_due_on"] == str(due)
    assert after["status"] == "OVERDUE"
    assert after["last_payment_id"] is None


def test_deleting_an_older_payment_leaves_the_bill_alone(client, signed_in):
    bill = add_bill(client, signed_in)
    first = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()
    second = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    client.delete(f"/transactions/{first['transaction']['id']}", headers=signed_in)
    after = client.get(f"/bills/{bill['id']}", headers=signed_in).json()

    assert after["next_due_on"] == second["bill"]["next_due_on"]
    assert after["last_payment_id"] == second["transaction"]["id"]


def test_payments_survive_deleting_the_bill(client, signed_in):
    bill = add_bill(client, signed_in)
    paid = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    client.delete(f"/bills/{bill['id']}", headers=signed_in)
    kept = client.get(f"/transactions/{paid['transaction']['id']}", headers=signed_in)

    assert kept.status_code == 200
    assert kept.json()["bill_id"] is None
    # With no bill left, deleting the payment is just a delete.
    assert client.delete(
        f"/transactions/{paid['transaction']['id']}", headers=signed_in
    ).status_code == 204


def test_one_bills_payments_can_be_listed(client, signed_in, second_user):
    bill = add_bill(client, signed_in)
    other = add_bill(client, signed_in, name="Internet")
    client.post(f"/bills/{bill['id']}/pay", headers=signed_in)
    client.post(f"/bills/{other['id']}/pay", headers=signed_in)

    mine = client.get("/transactions", headers=signed_in, params={"bill_id": bill["id"]}).json()
    theirs = client.get("/transactions", headers=second_user, params={"bill_id": bill["id"]}).json()

    assert [row["note"] for row in mine] == ["Bill: Phone"]
    assert theirs == []
