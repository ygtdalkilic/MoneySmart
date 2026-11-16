"""MS-097: bills (recurring payments), mark paid and skip.

Each test signs up a fresh account, so it sees only the bills it created.
Ownership between two users is in test_two_users.py, and "every route needs a
login" is checked for these routes by test_every_route_needs_login.py.
"""

from datetime import date, timedelta

import pytest

from app.bills import next_due_date

TODAY = date.today()


def make_bill(client, headers, **fields):
    body = {
        "name": "Netflix",
        "amount": "16.99",
        "category": "Entertainment",
        "frequency": "MONTHLY",
        "next_due_on": str(TODAY + timedelta(days=10)),
        **fields,
    }
    response = client.post("/bills", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


# --- The date arithmetic --------------------------------------------------

@pytest.mark.parametrize(
    ("due", "frequency", "expected"),
    [
        (date(2026, 11, 10), "WEEKLY", date(2026, 11, 17)),
        (date(2026, 12, 29), "WEEKLY", date(2027, 1, 5)),
        (date(2026, 11, 14), "MONTHLY", date(2026, 12, 14)),
        (date(2026, 12, 14), "MONTHLY", date(2027, 1, 14)),
        (date(2027, 1, 31), "MONTHLY", date(2027, 2, 28)),
        (date(2028, 1, 31), "MONTHLY", date(2028, 2, 29)),
        (date(2026, 10, 31), "MONTHLY", date(2026, 11, 30)),
        (date(2026, 11, 14), "YEARLY", date(2027, 11, 14)),
        (date(2028, 2, 29), "YEARLY", date(2029, 2, 28)),
    ],
)
def test_next_due_date_moves_one_period(due, frequency, expected):
    assert next_due_date(due, frequency) == expected


# --- Create, read, update, delete ------------------------------------------

def test_a_bill_can_be_created_with_sensible_defaults(client, signed_in):
    bill = make_bill(client, signed_in, name="  Netflix  ")

    assert bill["name"] == "Netflix"
    assert bill["type"] == "EXPENSE"
    assert bill["remind_days_before"] == 3
    assert bill["autopay"] is False
    assert bill["active"] is True
    assert bill["status"] == "UPCOMING"
    assert bill["days_until_due"] == 10
    assert "user_id" in bill


def test_bills_are_listed_soonest_first(client, signed_in):
    make_bill(client, signed_in, name="Later", next_due_on=str(TODAY + timedelta(days=20)))
    make_bill(client, signed_in, name="Sooner", next_due_on=str(TODAY + timedelta(days=5)))

    names = [b["name"] for b in client.get("/bills", headers=signed_in).json()]

    assert names == ["Sooner", "Later"]


def test_one_bill_can_be_read_updated_and_deleted(client, signed_in):
    bill = make_bill(client, signed_in)

    assert client.get(f"/bills/{bill['id']}", headers=signed_in).json()["name"] == "Netflix"

    updated = client.patch(
        f"/bills/{bill['id']}",
        headers=signed_in,
        json={"amount": "18.99", "note": "Price went up"},
    )
    assert updated.status_code == 200
    assert float(updated.json()["amount"]) == 18.99
    assert updated.json()["note"] == "Price went up"

    deleted = client.delete(f"/bills/{bill['id']}", headers=signed_in)
    assert deleted.status_code == 204
    assert client.get(f"/bills/{bill['id']}", headers=signed_in).status_code == 404


def test_an_update_with_nothing_in_it_is_refused(client, signed_in):
    bill = make_bill(client, signed_in)

    response = client.patch(f"/bills/{bill['id']}", headers=signed_in, json={})

    assert response.status_code == 400


def test_a_required_field_cannot_be_cleared(client, signed_in):
    bill = make_bill(client, signed_in)

    response = client.patch(f"/bills/{bill['id']}", headers=signed_in, json={"amount": None})

    assert response.status_code == 400
    assert "amount cannot be null" in response.json()["detail"]


def test_a_duplicate_name_is_a_409(client, signed_in):
    make_bill(client, signed_in, name="Rent")

    response = client.post(
        "/bills",
        headers=signed_in,
        json={"name": "Rent", "amount": "1400.00", "category": "Rent",
              "frequency": "MONTHLY", "next_due_on": str(TODAY)},
    )

    assert response.status_code == 409


def test_renaming_onto_another_bills_name_is_a_409(client, signed_in):
    make_bill(client, signed_in, name="Rent", category="Rent")
    other = make_bill(client, signed_in, name="Gym", category="Health")

    response = client.patch(f"/bills/{other['id']}", headers=signed_in, json={"name": "Rent"})

    assert response.status_code == 409


@pytest.mark.parametrize(
    ("fields", "status"),
    [
        ({"amount": "0"}, 422),
        ({"amount": "1e3"}, 422),
        ({"category": "Coffee"}, 422),
        ({"frequency": "DAILY"}, 422),
        ({"remind_days_before": 31}, 422),
        ({"name": "   "}, 422),
        ({"category": "Salary"}, 400),  # an income category on an expense
    ],
    ids=["zero amount", "exponent", "unknown category", "unknown frequency",
         "reminder too early", "blank name", "category of the other type"],
)
def test_bad_input_is_refused(client, signed_in, fields, status):
    body = {"name": "Bad", "amount": "10.00", "category": "Health",
            "frequency": "MONTHLY", "next_due_on": str(TODAY), **fields}

    response = client.post("/bills", headers=signed_in, json=body)

    assert response.status_code == status, response.text


def test_an_income_bill_is_allowed(client, signed_in):
    bill = make_bill(client, signed_in, name="Salary", type="INCOME", category="Salary",
                     amount="3200.00")

    assert bill["type"] == "INCOME"


# --- Status ----------------------------------------------------------------

def test_each_bill_gets_the_right_status(client, signed_in):
    make_bill(client, signed_in, name="Overdue", next_due_on=str(TODAY - timedelta(days=2)))
    make_bill(client, signed_in, name="Due today", next_due_on=str(TODAY))
    make_bill(client, signed_in, name="Due soon", next_due_on=str(TODAY + timedelta(days=3)))
    make_bill(client, signed_in, name="Upcoming", next_due_on=str(TODAY + timedelta(days=4)))
    make_bill(client, signed_in, name="Paused", next_due_on=str(TODAY), active=False)

    statuses = {b["name"]: b["status"] for b in client.get("/bills", headers=signed_in).json()}

    assert statuses == {
        "Overdue": "OVERDUE",
        "Due today": "DUE_SOON",
        "Due soon": "DUE_SOON",
        "Upcoming": "UPCOMING",
        "Paused": "PAUSED",
    }


def test_the_status_filter(client, signed_in):
    make_bill(client, signed_in, name="Overdue", next_due_on=str(TODAY - timedelta(days=1)))
    make_bill(client, signed_in, name="Due soon", next_due_on=str(TODAY + timedelta(days=1)))
    make_bill(client, signed_in, name="Upcoming", next_due_on=str(TODAY + timedelta(days=30)))

    def names(status):
        rows = client.get(f"/bills?status={status}", headers=signed_in).json()
        return [b["name"] for b in rows]

    assert names("overdue") == ["Overdue"]
    assert names("due_soon") == ["Due soon"]
    assert len(names("all")) == 3
    assert client.get("/bills?status=late", headers=signed_in).status_code == 422


def test_a_paused_bill_is_never_due_soon(client, signed_in):
    bill = make_bill(client, signed_in, next_due_on=str(TODAY + timedelta(days=1)))
    assert [b["id"] for b in client.get("/bills?status=due_soon", headers=signed_in).json()] == [bill["id"]]

    paused = client.patch(f"/bills/{bill['id']}", headers=signed_in, json={"active": False})

    assert paused.json()["status"] == "PAUSED"
    assert client.get("/bills?status=due_soon", headers=signed_in).json() == []


def test_the_status_is_measured_from_the_date_the_screen_sends(client, signed_in):
    make_bill(client, signed_in, next_due_on="2026-11-20")

    on_the_day = client.get("/bills?today=2026-11-20", headers=signed_in).json()[0]
    day_after = client.get("/bills?today=2026-11-21", headers=signed_in).json()[0]

    assert (on_the_day["status"], on_the_day["days_until_due"]) == ("DUE_SOON", 0)
    assert (day_after["status"], day_after["days_until_due"]) == ("OVERDUE", -1)


# --- Pay and skip ------------------------------------------------------------

def test_paying_records_a_transaction_and_moves_the_date(client, signed_in):
    bill = make_bill(client, signed_in, next_due_on=str(TODAY - timedelta(days=2)))

    response = client.post(f"/bills/{bill['id']}/pay", headers=signed_in)

    assert response.status_code == 200, response.text
    paid = response.json()
    transaction = paid["transaction"]
    assert transaction["type"] == "EXPENSE"
    assert transaction["category"] == "Entertainment"
    assert float(transaction["amount"]) == 16.99
    assert transaction["occurred_on"] == str(TODAY)
    assert transaction["note"] == "Bill: Netflix"
    assert paid["bill"]["next_due_on"] == str(
        next_due_date(TODAY - timedelta(days=2), "MONTHLY")
    )
    assert paid["bill"]["status"] != "OVERDUE"

    # It is a real transaction, in the user's list like any other.
    listed = client.get("/transactions", headers=signed_in).json()
    assert [t["id"] for t in listed] == [transaction["id"]]


def test_paying_on_jan_31_moves_to_feb_28(client, signed_in):
    bill = make_bill(client, signed_in, next_due_on="2027-01-31")

    paid = client.post(f"/bills/{bill['id']}/pay", headers=signed_in).json()

    assert paid["bill"]["next_due_on"] == "2027-02-28"


def test_paying_with_a_different_date_and_amount(client, signed_in):
    bill = make_bill(client, signed_in)
    yesterday = TODAY - timedelta(days=1)

    paid = client.post(
        f"/bills/{bill['id']}/pay",
        headers=signed_in,
        json={"paid_on": str(yesterday), "amount": "20.00"},
    ).json()

    assert paid["transaction"]["occurred_on"] == str(yesterday)
    assert float(paid["transaction"]["amount"]) == 20.00
    # The override is for this payment only; the bill keeps its amount.
    assert float(paid["bill"]["amount"]) == 16.99


def test_paying_in_the_future_is_refused_and_changes_nothing(client, signed_in):
    bill = make_bill(client, signed_in)

    response = client.post(
        f"/bills/{bill['id']}/pay",
        headers=signed_in,
        json={"paid_on": str(TODAY + timedelta(days=1))},
    )

    assert response.status_code == 400
    assert client.get("/transactions", headers=signed_in).json() == []
    assert client.get(f"/bills/{bill['id']}", headers=signed_in).json()["next_due_on"] == bill["next_due_on"]


def test_a_bill_linked_to_a_goal_pays_into_the_goal(client, signed_in):
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Trip", "target_amount": "1000.00",
              "target_date": str(TODAY + timedelta(days=365))},
    ).json()
    bill = make_bill(client, signed_in, name="Trip savings", category="Savings",
                     amount="100.00", savings_goal_id=goal["id"])

    client.post(f"/bills/{bill['id']}/pay", headers=signed_in)

    progress = client.get(f"/saving-goals/{goal['id']}", headers=signed_in).json()
    assert float(progress["saved_amount"]) == 100.00


def test_skipping_moves_the_date_without_a_transaction(client, signed_in):
    bill = make_bill(client, signed_in, frequency="WEEKLY", next_due_on="2026-11-10")

    response = client.post(f"/bills/{bill['id']}/skip", headers=signed_in)

    assert response.status_code == 200
    assert response.json()["next_due_on"] == "2026-11-17"
    assert client.get("/transactions", headers=signed_in).json() == []


def test_a_paused_bill_cannot_be_paid_or_skipped(client, signed_in):
    bill = make_bill(client, signed_in, active=False)

    assert client.post(f"/bills/{bill['id']}/pay", headers=signed_in).status_code == 400
    assert client.post(f"/bills/{bill['id']}/skip", headers=signed_in).status_code == 400
    assert client.get("/transactions", headers=signed_in).json() == []


@pytest.mark.parametrize("frequency", ["WEEKLY", "MONTHLY", "YEARLY"])
def test_a_bill_with_no_next_date_is_refused_and_nothing_is_recorded(
    client, signed_in, frequency
):
    # Dates stop at 9999-12-31, so this bill has no next due date. Paying or
    # skipping it was a 500, and must not leave a payment behind.
    bill = make_bill(client, signed_in, frequency=frequency, next_due_on="9999-12-30")

    for action in ("pay", "skip"):
        response = client.post(f"/bills/{bill['id']}/{action}", headers=signed_in)

        assert response.status_code == 400
        assert "too far in the future" in response.json()["detail"]

    assert client.get("/transactions", headers=signed_in).json() == []
    after = client.get(f"/bills/{bill['id']}", headers=signed_in).json()
    assert after["next_due_on"] == "9999-12-30"


def test_deleting_a_bill_keeps_the_payments_already_recorded(client, signed_in):
    bill = make_bill(client, signed_in)
    client.post(f"/bills/{bill['id']}/pay", headers=signed_in)

    client.delete(f"/bills/{bill['id']}", headers=signed_in)

    assert len(client.get("/transactions", headers=signed_in).json()) == 1
