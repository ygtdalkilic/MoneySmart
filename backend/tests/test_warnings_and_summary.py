"""MS-040: the four situations the budget warnings and the spending summary
have to get right before the demo.

    1. a budget at exactly its warning threshold   -> WARNING, not OK
    2. a budget at exactly its limit               -> EXCEEDED, not WARNING
    3. the summary service down                    -> a friendly message, not a crash
    4. a brand-new user with no data at all        -> empty answers, no errors

The boundaries in 1 and 2 are the whole point: "80% used" and "100% used" are
the two numbers a reader checks on the screen, and an off-by-a-cent mistake
there is invisible until someone's budget silently stops warning them.

Each test signs up its own account, so nothing another test (or the seeded
demo data) wrote can change the answer.
"""

from datetime import date, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.database import SessionLocal, get_db
from app.main import app

TODAY = date.today()

# A period that is open today, so today's expenses count toward it and
# GET /budgets/warnings (which asks about today) can see it.
PERIOD_START = TODAY - timedelta(days=5)
PERIOD_END = TODAY + timedelta(days=25)

# Every budget below is $100, so a dollar is a percent and the boundary
# amounts read directly: $80.00 is 80%, $100.00 is 100%.
LIMIT = "100.00"


def make_budget(client, headers, category, *, threshold=80):
    response = client.post(
        "/budgets",
        headers=headers,
        json={
            "category": category,
            "amount": LIMIT,
            "period_start": str(PERIOD_START),
            "period_end": str(PERIOD_END),
            "alert_threshold_percent": threshold,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def spend(client, headers, category, amount, occurred_on=None):
    response = client.post(
        "/transactions",
        headers=headers,
        json={
            "type": "EXPENSE",
            "amount": amount,
            "category": category,
            "occurred_on": str(occurred_on or TODAY),
        },
    )
    assert response.status_code == 201, response.text


def status_of(client, headers, budget_id):
    response = client.get(f"/budgets/{budget_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["alert_status"]


def warnings(client, headers):
    response = client.get(
        "/budgets/warnings", headers=headers, params={"active_on": str(TODAY)}
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def headers(signed_in):
    return signed_in


# ---------------------------------------------------------------------------
# 1. Exactly 80%
# ---------------------------------------------------------------------------

def test_exactly_the_threshold_counts_as_a_warning(client, headers):
    """$80.00 of a $100 budget that warns at 80% is a WARNING.

    "At or past the threshold" is the rule, so the boundary itself warns.
    """
    budget = make_budget(client, headers, "Dining", threshold=80)
    spend(client, headers, "Dining", "80.00")

    assert status_of(client, headers, budget["id"]) == "WARNING"
    assert [b["category"] for b in warnings(client, headers)] == ["Dining"]


def test_one_cent_below_the_threshold_is_still_ok(client, headers):
    """$79.99 is 79.99%, which rounds to 80% for display but must not warn.

    This is why app/budgets.py compares the exact amounts rather than the
    rounded spent_percent the screen shows.
    """
    budget = make_budget(client, headers, "Dining", threshold=80)
    spend(client, headers, "Dining", "79.99")

    assert status_of(client, headers, budget["id"]) == "OK"
    assert warnings(client, headers) == []


def test_the_threshold_boundary_moves_with_the_budgets_own_setting(client, headers):
    """A budget that warns at 50% warns at exactly $50.00, not at $80.00."""
    budget = make_budget(client, headers, "Transport", threshold=50)
    spend(client, headers, "Transport", "50.00")

    assert status_of(client, headers, budget["id"]) == "WARNING"


# ---------------------------------------------------------------------------
# 2. Exactly 100%
# ---------------------------------------------------------------------------

def test_exactly_the_limit_counts_as_exceeded(client, headers):
    """$100.00 of a $100 budget is EXCEEDED, not WARNING (BR7).

    Spending the whole limit means there is nothing left, so the stronger of
    the two states is the honest one.
    """
    budget = make_budget(client, headers, "Groceries")
    spend(client, headers, "Groceries", LIMIT)

    assert status_of(client, headers, budget["id"]) == "EXCEEDED"

    [warning] = warnings(client, headers)
    assert warning["alert_status"] == "EXCEEDED"
    assert float(warning["remaining_amount"]) == 0.0
    assert float(warning["spent_percent"]) == 100.0


def test_one_cent_below_the_limit_is_only_a_warning(client, headers):
    """$99.99 still leaves a cent, so it has not been exceeded."""
    budget = make_budget(client, headers, "Groceries")
    spend(client, headers, "Groceries", "99.99")

    assert status_of(client, headers, budget["id"]) == "WARNING"


def test_over_the_limit_reports_how_far_over(client, headers):
    """$120.00 of $100 is EXCEEDED, with the overspend as a negative remainder,
    which is what the screen turns into "$20.00 over"."""
    budget = make_budget(client, headers, "Shopping")
    spend(client, headers, "Shopping", "120.00")

    assert status_of(client, headers, budget["id"]) == "EXCEEDED"

    [warning] = warnings(client, headers)
    assert float(warning["remaining_amount"]) == -20.0
    assert float(warning["spent_percent"]) == 120.0


def test_over_budgets_are_listed_before_merely_warning_ones(client, headers):
    """The worst news comes first, so the top of the list is what to act on."""
    make_budget(client, headers, "Dining")
    spend(client, headers, "Dining", "85.00")        # WARNING
    make_budget(client, headers, "Transport")
    spend(client, headers, "Transport", LIMIT)       # EXCEEDED, exactly 100%

    assert [(b["category"], b["alert_status"]) for b in warnings(client, headers)] == [
        ("Transport", "EXCEEDED"),
        ("Dining", "WARNING"),
    ]


# ---------------------------------------------------------------------------
# 3. The summary service is down
# ---------------------------------------------------------------------------

# A session whose queries fail, which is how an unreachable database actually
# shows up: SQLAlchemy connects lazily, so the session is handed over fine and
# the failure arrives on the first query. `only_matching` narrows it to one
# query, so a test can break the summary while leaving sign-in working.
class FailingSession:
    def __init__(self, real, only_matching=None):
        self._real = real
        self._only_matching = only_matching

    def execute(self, statement, *args, **kwargs):
        sql = str(statement)
        if self._only_matching is None or self._only_matching in sql:
            raise OperationalError(sql, {}, Exception("connection refused"))
        return self._real.execute(statement, *args, **kwargs)

    # Everything else (commit, rollback, close) goes to the real session.
    def __getattr__(self, name):
        return getattr(self._real, name)


def _override_db(only_matching=None):
    def get_failing_db():
        real = SessionLocal()
        try:
            yield FailingSession(real, only_matching)
        finally:
            real.close()

    app.dependency_overrides[get_db] = get_failing_db


@pytest.fixture
def database_down():
    """Nothing can be read at all, including the signed-in user."""
    _override_db()
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def summary_query_fails():
    """Only the summary's own query fails; signing in still works, so this is
    the summary service being down rather than the whole app."""
    # The one query in app/spending_summary.py that computes the two totals.
    _override_db(only_matching="previous_month")
    yield
    app.dependency_overrides.pop(get_db, None)


def test_the_summary_says_it_is_unavailable_instead_of_crashing(
    client, headers, summary_query_fails
):
    """503 with a readable sentence, the same way /health/db answers.

    Before this was handled, the SQLAlchemy error escaped the route and the
    caller got a bare 500 with a stack trace in the logs. The frontend turns
    any failure here into "Your spending summary isn't available right now",
    so the dashboard still renders - the summary is extra context, not
    something the page depends on.
    """
    response = client.get("/spending-summary", headers=headers)

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The spending summary is unavailable right now. Please try again in a moment."
    )


def test_a_failing_summary_does_not_take_the_rest_of_the_app_with_it(
    client, headers, summary_query_fails
):
    """The budgets screen keeps working while the summary is down."""
    assert client.get("/budgets", headers=headers).status_code == 200
    assert client.get("/transactions", headers=headers).status_code == 200


def test_the_estimate_says_it_is_unavailable_instead_of_crashing(client, headers):
    # The estimate's first query is the one that finds the earliest expense.
    _override_db(only_matching="MIN(occurred_on)")
    try:
        response = client.get("/spending-summary/estimate", headers=headers)
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert "unavailable right now" in response.json()["detail"]


def test_the_unavailable_message_leaks_nothing_technical(
    client, headers, summary_query_fails
):
    """A user reads this message, so it must not contain SQL, a driver name
    or a connection string."""
    detail = client.get("/spending-summary", headers=headers).json()["detail"]

    lowered = detail.lower()
    for leak in ["select", "sqlalchemy", "psycopg", "traceback", "postgres", "://"]:
        assert leak not in lowered, f"message mentions {leak!r}: {detail}"


def test_a_database_that_is_down_entirely_is_a_503_not_a_500(
    client, headers, database_down
):
    """When nothing can be read, every protected route answers 503 with a
    sentence, because app/security.py handles it once for all of them. A 500
    would mean an unhandled crash and a stack trace in the logs."""
    for path in ["/budgets/warnings", "/spending-summary", "/transactions"]:
        response = client.get(path, headers=headers)

        assert response.status_code == 503, f"{path} answered {response.status_code}"
        assert "unavailable right now" in response.json()["detail"], path


# ---------------------------------------------------------------------------
# 4. A user with no data at all
# ---------------------------------------------------------------------------

def test_a_new_user_has_no_warnings(client, headers):
    """No budgets means an empty list, not an error and not someone else's."""
    assert warnings(client, headers) == []


def test_a_new_user_gets_no_summary_rather_than_a_made_up_one(client, headers):
    """With nothing to compare, `available` is false and `summary` is null;
    the screen turns that into "No summary yet"."""
    result = client.get("/spending-summary", headers=headers).json()

    assert result["available"] is False
    assert result["summary"] is None
    assert result["current_month"] == 0
    assert result["previous_month"] == 0
    assert result["percent_change"] is None


def test_a_new_user_gets_no_estimate_rather_than_a_made_up_one(client, headers):
    result = client.get("/spending-summary/estimate", headers=headers).json()

    assert result["available"] is False
    assert result["categories"] == []


def test_a_user_with_budgets_but_no_spending_has_no_warnings(client, headers):
    """A budget at 0% is on track, so it must not appear as a warning."""
    budget = make_budget(client, headers, "Entertainment")

    assert status_of(client, headers, budget["id"]) == "OK"
    assert warnings(client, headers) == []


def test_every_one_of_these_screens_needs_a_signed_in_user(client):
    """A signed-out visitor gets 401 from all three, never a crash or data."""
    for path in ["/budgets/warnings", "/spending-summary", "/spending-summary/estimate"]:
        assert client.get(path).status_code == 401, path
