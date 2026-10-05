"""Shared test setup.

Read the first block before adding tests: it is what keeps the suite away from
the shared Neon database.
"""

import os
import uuid

# app/database.py builds its engine the moment it is imported, reading
# DATABASE_URL. These two lines must therefore run BEFORE the `from app...`
# imports below, or the tests would use whatever is in backend/.env - which is
# the shared Neon database. docs/database/schema.sql starts with DROP TABLE,
# so a mistake here would destroy the team's data.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://captain@localhost:5432/moneysmart_test",
)

# Checked here, at import time, rather than in a fixture: app/database.py opens
# a connection as soon as it is imported a few lines below, so a check that ran
# later would already be too late to prevent it.
if "localhost" not in TEST_DATABASE_URL and "127.0.0.1" not in TEST_DATABASE_URL:
    raise SystemExit(
        f"Refusing to run: DATABASE_URL is not a local database "
        f"({TEST_DATABASE_URL}). Tests must never touch Neon."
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
