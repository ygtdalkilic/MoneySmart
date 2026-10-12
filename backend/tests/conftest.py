"""Shared test setup.

Read the first block before adding tests: it is what keeps the suite away from
the shared Neon database.
"""

import os
import uuid

from sqlalchemy.engine import make_url

# app/database.py builds its engine the moment it is imported, reading
# DATABASE_URL. These two lines must therefore run BEFORE the `from app...`
# imports below, or the tests would use whatever is in backend/.env - which is
# the shared Neon database. docs/database/schema.sql starts with DROP TABLE,
# so a mistake here would destroy the team's data.
# The default suits a stock local Postgres; set TEST_DATABASE_URL for any
# other user or password (see "Running the Tests" in the README).
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/moneysmart_test",
)

# Checked here, at import time, rather than in a fixture: app/database.py fixes
# its database the moment it is imported a few lines below, so a check that ran
# later would already be too late to prevent it.
# The host is parsed rather than searched for, so a Neon URL that merely
# contains "localhost" (in a password, say) is still refused, and so is one
# that overrides the host in its query string.
_url = make_url(TEST_DATABASE_URL)

if (
    _url.host not in {"localhost", "127.0.0.1", "::1"}
    or "host" in _url.query
    or "hostaddr" in _url.query
):
    raise SystemExit(
        f"Refusing to run: TEST_DATABASE_URL is not a local database "
        f"({_url.render_as_string(hide_password=True)}). "
        f"Tests must never touch Neon."
    )

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

# config.py requires JWT_SECRET (at least 32 characters) and has no default, so
# the app cannot even be imported without one. Tests sign their own tokens with
# this value; it is not used anywhere outside the test run.
os.environ.setdefault(
    "JWT_SECRET",
    "test-only-secret-not-used-anywhere-real-0123456789",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402


# Removes the accounts the tests created, so the local database does not fill up
# with them. Only touches emails starting with "test-", so the seeded demo users
# (alex.demo@, priya.demo@) are left alone.
@pytest.fixture(scope="session", autouse=True)
def clean_up_test_users():
    yield
    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM users WHERE email LIKE 'test-%'"))
        db.commit()
    finally:
        db.close()


@pytest.fixture
def client():
    """Calls the app directly, in this process. No uvicorn, no port, no waiting."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def fresh_email():
    """A different email for every test, so tests can run in any order and one
    test's sign-up can never collide with another's."""
    return f"test-{uuid.uuid4().hex[:12]}@example.com"


@pytest.fixture
def signed_in(client, fresh_email):
    """A brand-new account, signed in. Returns the headers to send with a
    request. A new account starts with no data, so a test sees only what it
    created itself."""
    token = client.post(
        "/auth/register",
        json={"email": fresh_email, "password": "Password123!"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def second_user(client):
    """A second new account, for tests about one user not seeing another's data."""
    token = client.post(
        "/auth/register",
        json={
            "email": f"test-{uuid.uuid4().hex[:12]}@example.com",
            "password": "Password123!",
        },
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
