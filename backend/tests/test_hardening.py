"""Limits on what the API accepts, and what it sends back.

Each of these was found by poking the running app from the outside and
seeing it allow something it should not: "password" as a password, twelve
wrong passwords in a row with no pause, a ten-billion-dollar coffee, a
transaction dated in the year 1000, and an API with no security headers.
"""

import uuid
from datetime import date, timedelta

import pytest

from app import rate_limit

PASSWORD = "Password123!"
TODAY = date.today()


@pytest.fixture(autouse=True)
def forget_failed_logins():
    """One test's wrong passwords must not lock out the next."""
    rate_limit.reset_all()
    yield
    rate_limit.reset_all()


def register(client, password=PASSWORD, email=None):
    return client.post(
        "/auth/register",
        json={"email": email or f"test-{uuid.uuid4().hex[:12]}@example.com",
              "password": password},
    )


# ------------------------------------------------------------- passwords

@pytest.mark.parametrize(
    "password",
    [
        "password",      # the first one anybody tries
        "Password",      # same, capitalised
        "12345678",      # a run of digits
        "abcdefgh",      # a run of letters
        "aaaaaaaa",      # one character over and over
        "qwerty123",     # a keyboard walk off the common list
        "moneysmart",    # the name of the app
    ],
)
def test_a_guessable_password_is_refused(client, password):
    response = register(client, password)

    assert response.status_code == 422, f"{password!r} was accepted"


@pytest.mark.parametrize(
    "password",
    ["Password123!", "correct horse battery staple", "7Rk$muz2Qpl", "a-long-enough-one"],
)
def test_a_reasonable_password_is_accepted(client, password):
    """Length and unpredictability, not "must contain a symbol"."""
    assert register(client, password).status_code == 201, password


def test_a_short_password_is_still_refused(client):
    assert register(client, "Ab3$x").status_code == 422


# ---------------------------------------------------- guessing passwords

def test_repeated_wrong_passwords_are_throttled(client, fresh_email):
    register(client, email=fresh_email)

    codes = []
    for _ in range(8):
        codes.append(
            client.post(
                "/auth/login", json={"email": fresh_email, "password": "wrong"}
            ).status_code
        )

    assert codes[:5] == [401] * 5, "the first few tries just fail"
    assert codes[5:] == [429] * 3, f"then it stops answering: {codes}"


def test_the_throttle_says_how_long_to_wait(client, fresh_email):
    register(client, email=fresh_email)
    for _ in range(6):
        client.post("/auth/login", json={"email": fresh_email, "password": "no"})

    response = client.post(
        "/auth/login", json={"email": fresh_email, "password": "no"}
    )

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0
    assert "try again" in response.json()["detail"].lower()


def test_the_throttle_does_not_lock_out_an_unrelated_account(client, fresh_email):
    """Guessing at one address must not stop someone else signing in."""
    register(client, email=fresh_email)
    other = f"test-{uuid.uuid4().hex[:12]}@example.com"
    register(client, email=other)

    for _ in range(8):
        client.post("/auth/login", json={"email": fresh_email, "password": "no"})

    allowed = client.post("/auth/login", json={"email": other, "password": PASSWORD})

    assert allowed.status_code == 200


def test_signing_in_correctly_clears_the_count(client, fresh_email):
    register(client, email=fresh_email)
    for _ in range(4):
        client.post("/auth/login", json={"email": fresh_email, "password": "no"})

    assert client.post(
        "/auth/login", json={"email": fresh_email, "password": PASSWORD}
    ).status_code == 200

    # The four misses are forgotten, so there are five fresh tries.
    codes = [
        client.post(
            "/auth/login", json={"email": fresh_email, "password": "no"}
        ).status_code
        for _ in range(5)
    ]
    assert codes == [401] * 5, codes


# ----------------------------------------------------------- the numbers

def test_an_impossible_amount_is_refused(client, signed_in):
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "9999999999.99",
              "category": "Dining", "occurred_on": str(TODAY)},
    )

    assert response.status_code == 422
    assert "or less" in response.text


def test_scientific_notation_is_refused_rather_than_multiplied(client, signed_in):
    """"1e5" used to be stored as 100000.00 without a word to the user."""
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "1e5",
              "category": "Dining", "occurred_on": str(TODAY)},
    )

    assert response.status_code == 422
    assert "plain number" in response.text


def test_a_normal_amount_is_unaffected(client, signed_in):
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "24.99",
              "category": "Dining", "occurred_on": str(TODAY)},
    )

    assert response.status_code == 201


def test_a_budget_limit_has_the_same_ceiling(client, signed_in):
    response = client.post(
        "/budgets",
        headers=signed_in,
        json={"category": "Dining", "amount": "9999999999.99",
              "month": f"{TODAY.year:04d}-{TODAY.month:02d}"},
    )

    assert response.status_code == 422


def test_a_goal_target_has_the_same_ceiling(client, signed_in):
    response = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Too much", "target_amount": "9999999999.99",
              "target_date": str(TODAY + timedelta(days=365))},
    )

    assert response.status_code == 422


# ------------------------------------------------------------- the dates

def test_a_date_from_the_year_1000_is_refused(client, signed_in):
    """A mistyped year used to be stored, and then poisoned every total and
    chart it appeared in."""
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "5.00",
              "category": "Dining", "occurred_on": "1000-01-01"},
    )

    assert response.status_code == 422
    assert "1900" in response.text


def test_an_old_but_plausible_date_is_still_allowed(client, signed_in):
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "5.00",
              "category": "Dining", "occurred_on": "1995-06-15"},
    )

    assert response.status_code == 201


def test_a_future_transaction_is_still_refused(client, signed_in):
    response = client.post(
        "/transactions",
        headers=signed_in,
        json={"type": "EXPENSE", "amount": "5.00", "category": "Dining",
              "occurred_on": str(TODAY + timedelta(days=1))},
    )

    assert response.status_code == 400


# --------------------------------------------------------------- headers

@pytest.mark.parametrize(
    "header,expected",
    [
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
        ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
    ],
)
def test_every_response_carries_its_security_headers(client, header, expected):
    """MS-047 set these on the static site. The API is a separate service on
    its own address and had none."""
    assert client.get("/").headers.get(header) == expected


def test_the_headers_are_there_on_an_error_too(client):
    assert client.get("/transactions").status_code == 401
    assert client.get("/transactions").headers.get("X-Content-Type-Options") == "nosniff"


def test_hsts_is_not_set_on_plain_http(client):
    """It would pin a developer's browser to HTTPS for all of localhost."""
    assert "Strict-Transport-Security" not in client.get("/").headers


def test_hsts_is_set_when_the_request_arrived_over_https(client):
    response = client.get("/", headers={"X-Forwarded-Proto": "https"})

    assert "max-age=" in response.headers.get("Strict-Transport-Security", "")
