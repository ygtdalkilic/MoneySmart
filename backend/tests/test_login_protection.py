"""MS-091: someone guessing passwords is slowed down.

The rule (#105): five wrong passwords for the same email within a minute, and
that email is refused with 429 "Too many attempts. Try again in a minute."
until a minute has passed. A correct password resets the count.

test_hardening.py (MS-057) already checks the 429 on the sixth try, that a
different email is unaffected and that a correct login clears the count.
These are the rest: the clock, the right password while locked, and the
things a guesser can change between tries.
"""

import uuid

import pytest

from app import rate_limit

PASSWORD = "Password123!"
TOO_MANY = "Too many attempts. Try again in a minute."


@pytest.fixture(autouse=True)
def forget_failed_logins():
    """One test's wrong passwords must not lock out the next."""
    rate_limit.reset_all()
    yield
    rate_limit.reset_all()


@pytest.fixture
def clock(monkeypatch):
    """A clock the test moves by hand, so "a minute later" takes no time."""
    now = [1_000.0]
    monkeypatch.setattr(rate_limit, "_now", lambda: now[0])

    def advance(seconds):
        now[0] += seconds

    return advance


@pytest.fixture
def account(client):
    email = f"test-{uuid.uuid4().hex[:12]}@example.com"
    response = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return email


def login(client, email, password="wrong-password", headers=None):
    return client.post(
        "/auth/login",
        json={"email": email, "password": password},
        headers=headers or {},
    )


def five_wrong(client, email):
    codes = [login(client, email).status_code for _ in range(5)]
    assert codes == [401] * 5, codes


def test_the_sixth_try_gets_the_plain_message(client, account):
    five_wrong(client, account)

    response = login(client, account)

    assert response.status_code == 429
    assert response.json()["detail"] == TOO_MANY
    assert 0 < int(response.headers["Retry-After"]) <= 60


def test_while_locked_even_the_right_password_waits(client, account):
    # Otherwise a guesser who keeps going would still find the password: the
    # lock has to apply to the try, not only to wrong answers.
    five_wrong(client, account)

    assert login(client, account, PASSWORD).status_code == 429


def test_after_a_minute_it_is_allowed_again(client, account, clock):
    five_wrong(client, account)

    clock(59)
    assert login(client, account, PASSWORD).status_code == 429

    clock(1)
    assert login(client, account, PASSWORD).status_code == 200


def test_tries_spread_over_more_than_a_minute_are_not_blocked(client, account, clock):
    # Someone who mistypes now and then is never locked out.
    for _ in range(4):
        assert login(client, account).status_code == 401
    clock(61)

    codes = [login(client, account).status_code for _ in range(4)]

    assert codes == [401] * 4


def test_the_same_email_in_different_case_counts_together(client, account):
    five_wrong(client, account.upper())

    assert login(client, account).status_code == 429


def test_a_made_up_forwarded_address_does_not_reset_the_count(client, account):
    # X-Forwarded-For is a header the caller writes. If it chose the counter,
    # a script could send a new made-up address with every guess and never be
    # stopped.
    codes = [
        login(client, account, headers={"X-Forwarded-For": f"203.0.113.{n}"}).status_code
        for n in range(8)
    ]

    assert codes == [401] * 5 + [429] * 3, codes


def test_an_unknown_email_is_counted_the_same_way(client):
    # Answering 429 only for real accounts would tell a guesser which emails
    # exist, which the identical 401 message is there to prevent.
    nobody = f"test-{uuid.uuid4().hex[:12]}@example.com"
    five_wrong(client, nobody)

    assert login(client, nobody).status_code == 429
