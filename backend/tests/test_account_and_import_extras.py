"""Looking after the account, and the import's newer abilities.

MS-124  a still-valid login can be renewed without signing in again
MS-092  change password (needs the current one)
MS-093  delete my account and everything in it
MS-129  undo an import
MS-130  a bank's own CSV (date, description, signed amount) imports as it is
"""

from datetime import date, timedelta

import jwt

from app import rate_limit
from app.config import get_settings
from tests.test_import import upload

PASSWORD = "Password123!"
NEW_PASSWORD = "a-much-Better-0ne"


def login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


# --- MS-124: refresh ---------------------------------------------------------


def test_a_valid_login_can_be_renewed(client, signed_in, fresh_email):
    response = client.post("/auth/refresh", headers=signed_in)

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == fresh_email
    # The new token works on its own.
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200


def test_an_expired_login_cannot_be_renewed(client, signed_in):
    old = signed_in["Authorization"].split()[1]
    settings = get_settings()
    payload = jwt.decode(old, settings.jwt_secret, algorithms=["HS256"])
    payload["exp"] = payload["iat"] - 60 if "iat" in payload else 1
    expired = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")

    response = client.post("/auth/refresh", headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


# --- MS-092: change password -------------------------------------------------


def test_changing_the_password_needs_the_current_one(client, signed_in, fresh_email):
    wrong = client.post(
        "/auth/change-password",
        headers=signed_in,
        json={"current_password": "not-it-at-all", "new_password": NEW_PASSWORD},
    )

    # 400, not 401: a 401 would make the screen sign the user out.
    assert wrong.status_code == 400
    assert login(client, fresh_email, PASSWORD).status_code == 200


def test_after_a_change_only_the_new_password_signs_in(client, signed_in, fresh_email):
    changed = client.post(
        "/auth/change-password",
        headers=signed_in,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert changed.status_code == 204
    assert login(client, fresh_email, PASSWORD).status_code == 401
    rate_limit.reset_all()
    assert login(client, fresh_email, NEW_PASSWORD).status_code == 200


def test_the_new_password_passes_the_same_checks_as_sign_up(client, signed_in):
    for weak in ("short", "password123", "aaaaaaaa"):
        response = client.post(
            "/auth/change-password",
            headers=signed_in,
            json={"current_password": PASSWORD, "new_password": weak},
        )
        assert response.status_code == 422, weak


def test_the_new_password_must_be_different(client, signed_in):
    response = client.post(
        "/auth/change-password",
        headers=signed_in,
        json={"current_password": PASSWORD, "new_password": PASSWORD},
    )

    assert response.status_code == 400


def test_guessing_the_current_password_is_slowed_down(client, signed_in):
    rate_limit.reset_all()
    answers = [
        client.post(
            "/auth/change-password",
            headers=signed_in,
            json={"current_password": f"wrong-guess-{n}", "new_password": NEW_PASSWORD},
        ).status_code
        for n in range(7)
    ]
    rate_limit.reset_all()

    assert answers[:5] == [400] * 5
    assert answers[5:] == [429, 429]


# --- MS-093: delete account --------------------------------------------------


def test_deleting_the_account_needs_the_password(client, signed_in):
    response = client.post(
        "/auth/delete-account", headers=signed_in, json={"password": "not-it-at-all"}
    )

    assert response.status_code == 400
    assert client.get("/auth/me", headers=signed_in).status_code == 200


def test_deleting_the_account_removes_everything_it_owned(
    client, signed_in, fresh_email, second_user
):
    from sqlalchemy import text

    from app.database import SessionLocal

    today = date.today()
    user_id = client.get("/auth/me", headers=signed_in).json()["id"]
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Trip", "target_amount": "500", "target_date": str(today + timedelta(days=30))},
    ).json()
    client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "5", "category": "Savings",
              "occurred_on": str(today), "savings_goal_id": goal["id"]},
    )
    client.post(
        "/budgets", headers=signed_in,
        json={"category": "Dining", "amount": "100", "month": f"{today.year:04d}-{today.month:02d}"},
    )
    client.post(
        "/bills", headers=signed_in,
        json={"name": "Phone", "amount": "50", "category": "Utilities",
              "frequency": "MONTHLY", "next_due_on": str(today)},
    )
    # Someone else's data must be untouched.
    client.post(
        "/transactions", headers=second_user,
        json={"type": "EXPENSE", "amount": "7", "category": "Dining", "occurred_on": str(today)},
    )

    deleted = client.post(
        "/auth/delete-account", headers=signed_in, json={"password": PASSWORD}
    )

    assert deleted.status_code == 204
    # The old token is refused, and the email can no longer sign in.
    assert client.get("/auth/me", headers=signed_in).status_code == 401
    assert login(client, fresh_email, PASSWORD).status_code == 401

    db = SessionLocal()
    try:
        for table in ("transactions", "budgets", "savings_goals", "bills"):
            left = db.execute(
                text(f"SELECT COUNT(*) FROM {table} WHERE user_id = :user_id"),
                {"user_id": user_id},
            ).scalar_one()
            assert left == 0, table
    finally:
        db.close()

    assert len(client.get("/transactions", headers=second_user).json()) == 1


# --- MS-129: undo an import --------------------------------------------------

HEADER = "date,type,category,amount\n"


def test_an_import_can_be_undone_in_one_step(client, signed_in):
    client.post(
        "/transactions", headers=signed_in,
        json={"type": "EXPENSE", "amount": "9", "category": "Dining", "occurred_on": "2026-09-01"},
    )
    body = upload(
        client, signed_in,
        HEADER + "2026-09-02,EXPENSE,Groceries,10\n2026-09-03,EXPENSE,Groceries,11\n",
    ).json()

    undone = client.delete(f"/transactions/import/{body['batch']}", headers=signed_in)
    again = client.delete(f"/transactions/import/{body['batch']}", headers=signed_in)
    left = client.get("/transactions", headers=signed_in).json()

    assert undone.status_code == 200
    assert undone.json() == {"removed": 2}
    # The typed transaction is still there; only the upload went.
    assert [row["category"] for row in left] == ["Dining"]
    assert again.status_code == 404


def test_someone_elses_import_cannot_be_undone(client, signed_in, second_user):
    body = upload(client, signed_in, HEADER + "2026-09-02,EXPENSE,Groceries,10\n").json()

    response = client.delete(f"/transactions/import/{body['batch']}", headers=second_user)

    assert response.status_code == 404
    assert len(client.get("/transactions", headers=signed_in).json()) == 1


# --- MS-130: a bank's own file -----------------------------------------------


def test_a_bank_file_imports_as_it_is(client, signed_in):
    body = upload(
        client, signed_in,
        "Date,Description,Amount\n"
        "11/03/2026,TIM HORTONS #123,-4.50\n"
        '11/04/2026,PAYROLL DEPOSIT,"$1,250.00"\n'
        "2026-11-05,PRESTO FARE,-3.35\n",
    ).json()

    rows = {row["note"]: row for row in client.get("/transactions", headers=signed_in).json()}

    assert body["saved"] == 3
    assert body["errors"] == []
    # What was assumed is said out loud.
    assert len(body["notes"]) == 3
    assert rows["TIM HORTONS #123"]["type"] == "EXPENSE"
    assert rows["TIM HORTONS #123"]["amount"] == 4.5
    assert rows["TIM HORTONS #123"]["occurred_on"] == "2026-11-03"
    assert rows["TIM HORTONS #123"]["category"] == "Other"
    assert rows["PAYROLL DEPOSIT"]["type"] == "INCOME"
    assert rows["PAYROLL DEPOSIT"]["amount"] == 1250.0


def test_with_a_type_column_a_negative_amount_is_still_a_mistake(client, signed_in):
    body = upload(
        client, signed_in, HEADER + "2026-09-02,EXPENSE,Groceries,-10\n"
    ).json()

    assert body["saved"] == 0
    assert body["errors"] == [{"row": 2, "reason": "amount: must be greater than 0"}]
    assert body["notes"] == []


def test_a_bank_file_still_needs_a_date_and_an_amount(client, signed_in):
    response = upload(client, signed_in, "Description,Amount\nCoffee,-4.50\n")

    assert response.status_code == 400
    assert response.json()["detail"].startswith("Missing column(s): date.")


def test_a_zero_or_wordy_amount_in_a_bank_file_is_refused(client, signed_in):
    body = upload(
        client, signed_in,
        "Date,Description,Amount\n2026-09-02,Nothing,0.00\n2026-09-02,Words,n/a\n",
    ).json()

    assert body["saved"] == 0
    assert [error["row"] for error in body["errors"]] == [2, 3]
