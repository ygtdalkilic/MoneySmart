"""MS-020: log in, log out, invalid credentials, protected routes.

The four checks the task asks for are the first four tests, named so the
mapping is obvious. The rest cover the two things that would be most damaging
if they broke: one user reading another user's data.

Signing in is just POST /auth/login, which returns a token. There is no logout
endpoint by design: the server stores no session, so logging out is the browser
throwing its copy of the token away. test_a_token_still_works_until_it_expires
records that, so the behaviour is deliberate rather than an oversight.
"""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import text

from app.config import get_settings
from app.database import SessionLocal

PASSWORD = "Password123!"

# Set by docs/database/seed-data.sql. Both demo accounts use this password.
SEED_PASSWORD = "Password123!"
ALEX_EMAIL = "alex.demo@example.com"
PRIYA_EMAIL = "priya.demo@example.com"


def register(client, email, password=PASSWORD):
    return client.post(
        "/auth/register",
        json={"email": email, "password": password},
    )


def login(client, email, password=PASSWORD):
    return client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def token_for(client, email, password=PASSWORD):
    response = login(client, email, password)

    assert response.status_code == 200, f"could not sign in as {email}"

    return response.json()["access_token"]


# CHECK 1 of 4: invalid credentials - wrong password
def test_login_with_the_wrong_password_is_rejected(client, fresh_email):
    register(client, fresh_email)

    response = login(client, fresh_email, "definitely-not-the-password")

    assert response.status_code == 401
    # The message must not say whether it was the email or the password that
    # was wrong, or the login form could be used to find out who has an account.
    assert response.json()["detail"] == "Incorrect email or password"


# CHECK 1 of 4 (same rule, other half): an email with no account gets the
# identical message, so the two cases cannot be told apart.
def test_login_with_an_unknown_email_gives_the_same_message(client, fresh_email):
    response = login(client, fresh_email)

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


# CHECK 2 of 4: the same email cannot be registered twice
def test_registering_the_same_email_twice_is_rejected(client, fresh_email):
    first = register(client, fresh_email)

    assert first.status_code == 201

    second = register(client, fresh_email, "AnotherPassword456!")

    assert second.status_code == 409
    assert "already exists" in second.json()["detail"].lower()


# CHECK 2 of 4 (same rule): email case must not create a second account.
# The database's UNIQUE constraint is case-sensitive, so the application
# lowercases the address first.
def test_the_same_email_in_different_case_is_still_a_duplicate(client, fresh_email):
    assert register(client, fresh_email).status_code == 201

    second = register(client, fresh_email.upper(), "AnotherPassword456!")

    assert second.status_code == 409


# CHECK 3 of 4: protected routes refuse anyone who is not signed in
@pytest.mark.parametrize(
    "path",
    ["/transactions", "/budgets", "/saving-goals", "/auth/me"],
)
def test_protected_routes_refuse_a_request_with_no_token(client, path):
    response = client.get(path)

    assert response.status_code == 401
    assert response.json()["detail"] == "Not signed in"


# CHECK 3 of 4 (same rule): a token that is not a real token is refused too.
def test_a_made_up_token_is_refused(client):
    response = client.get("/transactions", headers=auth_header("not-a-real-token"))

    assert response.status_code == 401


# CHECK 3 of 4 (same rule): a token signed with the wrong secret is refused.
# This is what stops someone writing their own token to log in as anyone.
def test_a_token_signed_with_the_wrong_secret_is_refused(client, fresh_email):
    user_id = register(client, fresh_email).json()["user"]["id"]
    now = datetime.now(UTC)

    forged = jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=60)},
        "this-is-not-the-servers-secret-key-at-all",
        algorithm="HS256",
    )

    response = client.get("/transactions", headers=auth_header(forged))

    assert response.status_code == 401


# CHECK 4 of 4: an expired login is refused
def test_an_expired_token_is_refused(client, fresh_email):
    user_id = register(client, fresh_email).json()["user"]["id"]

    # Build a token that expired an hour ago, rather than waiting for a real one
    # to run out. It is signed with the real secret, so the only thing wrong
    # with it is the expiry time.
    an_hour_ago = datetime.now(UTC) - timedelta(hours=1)
    expired = jwt.encode(
        {"sub": str(user_id), "iat": an_hour_ago, "exp": an_hour_ago},
        get_settings().jwt_secret,
        algorithm="HS256",
    )

    response = client.get("/transactions", headers=auth_header(expired))

    assert response.status_code == 401
    # A separate message from "Not signed in", so the screen can tell the user
    # their session ran out instead of just sending them back to the login page.
    assert "expired" in response.json()["detail"].lower()


# Logging out: there is no endpoint, because there is nothing on the server to
# delete. A token stays valid until it expires, so signing out means the browser
# discarding it. Written down as a test so the design is on the record.
def test_a_token_still_works_until_it_expires(client, fresh_email):
    register(client, fresh_email)
    token = token_for(client, fresh_email)

    assert client.get("/auth/me", headers=auth_header(token)).status_code == 200

    # "Logging out" happens entirely in the browser: it forgets the token. The
    # same token still works if it is sent again, which is why the login time
    # is kept short (JWT_EXPIRE_MINUTES).
    assert client.get("/auth/me", headers=auth_header(token)).status_code == 200


def test_a_signed_in_user_only_sees_their_own_transactions(client):
    token = token_for(client, ALEX_EMAIL, SEED_PASSWORD)

    response = client.get("/transactions", headers=auth_header(token))

    assert response.status_code == 200

    rows = response.json()

    assert rows, "the seeded demo account should have transactions"

    with SessionLocal() as db:
        alex_id = db.execute(
            text("SELECT id FROM users WHERE email = :email"),
            {"email": ALEX_EMAIL},
        ).scalar_one()

    assert {str(row["user_id"]) for row in rows} == {str(alex_id)}


def test_one_user_cannot_read_another_users_transaction(client):
    with SessionLocal() as db:
        priyas_transaction_id = db.execute(
            text("""
                SELECT t.id
                FROM transactions t
                JOIN users u ON u.id = t.user_id
                WHERE u.email = :email
                LIMIT 1
            """),
            {"email": PRIYA_EMAIL},
        ).scalar_one()

    alex_token = token_for(client, ALEX_EMAIL, SEED_PASSWORD)

    response = client.get(
        f"/transactions/{priyas_transaction_id}",
        headers=auth_header(alex_token),
    )

    # 404, not 403: confirming the row exists would itself leak information.
    assert response.status_code == 404


def test_one_user_cannot_read_another_users_budget(client):
    with SessionLocal() as db:
        priyas_budget_id = db.execute(
            text("""
                SELECT b.id
                FROM budgets b
                JOIN users u ON u.id = b.user_id
                WHERE u.email = :email
                LIMIT 1
            """),
            {"email": PRIYA_EMAIL},
        ).scalar_one()

    alex_token = token_for(client, ALEX_EMAIL, SEED_PASSWORD)

    response = client.get(
        f"/budgets/{priyas_budget_id}",
        headers=auth_header(alex_token),
    )

    assert response.status_code == 404


# Each kind of row a user owns: its table and its API path. Fixed names, never
# user input, so putting them into the SQL below is safe.
OWNED_ROWS = {
    "budget": ("budgets", "/budgets"),
    "saving_goal": ("savings_goals", "/saving-goals"),
    "transaction": ("transactions", "/transactions"),
}


def priyas_row(table):
    """One of Priya's rows, exactly as stored."""
    with SessionLocal() as db:
        row = db.execute(
            text(f"""
                SELECT r.*
                FROM {table} r
                JOIN users u ON u.id = r.user_id
                WHERE u.email = :email
                ORDER BY r.id
                LIMIT 1
            """),
            {"email": PRIYA_EMAIL},
        ).mappings().one()

    return dict(row)


def row_by_id(table, row_id):
    """The row as stored now, or None if it is gone."""
    with SessionLocal() as db:
        row = db.execute(
            text(f"SELECT * FROM {table} WHERE id = :row_id"),
            {"row_id": row_id},
        ).mappings().first()

    return dict(row) if row else None


def test_one_user_cannot_read_another_users_saving_goal(client):
    priyas_goal = priyas_row("savings_goals")
    alex_token = token_for(client, ALEX_EMAIL, SEED_PASSWORD)

    response = client.get(
        f"/saving-goals/{priyas_goal['id']}",
        headers=auth_header(alex_token),
    )

    assert response.status_code == 404


# Editing or deleting by id used to work for anyone who knew the id. Both must
# now answer 404 and leave the row exactly as it was.
@pytest.mark.parametrize("kind", OWNED_ROWS)
def test_one_user_cannot_change_another_users_row(client, kind):
    table, path = OWNED_ROWS[kind]
    before = priyas_row(table)
    alex_token = token_for(client, ALEX_EMAIL, SEED_PASSWORD)

    response = client.patch(
        f"{path}/{before['id']}",
        json={"note": "changed by someone else"},
        headers=auth_header(alex_token),
    )

    assert response.status_code == 404
    assert row_by_id(table, before["id"]) == before


@pytest.mark.parametrize("kind", OWNED_ROWS)
def test_one_user_cannot_delete_another_users_row(client, kind):
    table, path = OWNED_ROWS[kind]
    priyas = priyas_row(table)
    alex_token = token_for(client, ALEX_EMAIL, SEED_PASSWORD)

    response = client.delete(
        f"{path}/{priyas['id']}",
        headers=auth_header(alex_token),
    )

    assert response.status_code == 404
    assert row_by_id(table, priyas["id"]) is not None


def test_a_new_account_can_sign_in_and_starts_empty(client, fresh_email):
    created = register(client, fresh_email)

    assert created.status_code == 201
    # Register signs the user straight in, so the frontend does not have to
    # call login immediately afterwards.
    assert created.json()["access_token"]
    assert created.json()["user"]["email"] == fresh_email

    token = token_for(client, fresh_email)
    response = client.get("/transactions", headers=auth_header(token))

    assert response.status_code == 200
    assert response.json() == []


def test_the_password_is_never_stored_in_the_database(client, fresh_email):
    register(client, fresh_email)

    with SessionLocal() as db:
        stored = db.execute(
            text("SELECT password_hash FROM users WHERE email = :email"),
            {"email": fresh_email},
        ).scalar_one()

    assert PASSWORD not in stored
    # bcrypt hashes start with $2b$. Checking the shape proves a hash was
    # stored rather than the password itself.
    assert stored.startswith("$2b$")
