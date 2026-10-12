"""MS-030: download the filtered transactions as a CSV file.

The task is finished when the downloaded file matches what the list shows, so
the main test asks the list and the export the same question and compares the
answers. Each test uses a fresh account, so the seeded data cannot change the
result.
"""

import csv
import io
from datetime import date, timedelta

import pytest

PASSWORD = "Password123!"


def sign_up(client, email):
    token = client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def add(client, headers, **fields):
    response = client.post("/transactions", headers=headers, json=fields)

    assert response.status_code == 201, response.text

    return response.json()


def read_csv(response):
    """The file's rows as dicts, keyed by the header row."""
    body = response.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(body)))


@pytest.fixture
def headers(client, fresh_email):
    """A new account with a mix of income and expenses over three days."""
    headers = sign_up(client, fresh_email)
    today = date.today()

    add(client, headers, type="INCOME", amount="2000.00", category="Salary",
        occurred_on=str(today - timedelta(days=2)), payment_method="Deposit")
    add(client, headers, type="EXPENSE", amount="12.50", category="Dining",
        occurred_on=str(today - timedelta(days=1)), note="Lunch")
    add(client, headers, type="EXPENSE", amount="80.00", category="Groceries",
        occurred_on=str(today - timedelta(days=1)))
    add(client, headers, type="EXPENSE", amount="4.25", category="Dining",
        occurred_on=str(today), note="Coffee")

    return headers


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"type": "EXPENSE"},
        {"category": "Dining"},
        {"start_date": str(date.today() - timedelta(days=1))},
        {"type": "EXPENSE", "end_date": str(date.today() - timedelta(days=1))},
    ],
    ids=["no filters", "type", "category", "from date", "type and to date"],
)
def test_the_file_matches_the_list_for_the_same_filters(client, headers, filters):
    listed = client.get("/transactions", headers=headers, params=filters).json()
    exported = read_csv(
        client.get("/transactions/export", headers=headers, params=filters)
    )

    # Same rows, in the same order, with the same values.
    assert [
        (row["date"], row["type"], row["category"], row["amount"], row["note"])
        for row in exported
    ] == [
        (t["occurred_on"], t["type"], t["category"], f"{float(t['amount']):.2f}", t["note"] or "")
        for t in listed
    ]


def test_the_file_is_a_csv_download_with_a_header_row(client, headers):
    response = client.get("/transactions/export", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].startswith("attachment;")
    assert ".csv" in response.headers["content-disposition"]

    header = response.content.decode("utf-8-sig").splitlines()[0]

    assert header == "date,type,category,amount,payment_method,saving_goal,note"


def test_no_matching_transactions_gives_just_the_header(client, headers):
    response = client.get(
        "/transactions/export",
        headers=headers,
        params={"category": "Rent"},
    )

    assert response.status_code == 200
    assert read_csv(response) == []


def test_a_goal_contribution_shows_the_goal_name(client, fresh_email):
    headers = sign_up(client, fresh_email)
    goal = client.post(
        "/saving-goals",
        headers=headers,
        json={
            "name": "New Bike",
            "target_amount": "500.00",
            "target_date": str(date.today() + timedelta(days=90)),
        },
    ).json()
    add(client, headers, type="EXPENSE", amount="50.00", category="Savings",
        occurred_on=str(date.today()), savings_goal_id=goal["id"])

    [row] = read_csv(client.get("/transactions/export", headers=headers))

    assert row["saving_goal"] == "New Bike"


def test_text_that_a_spreadsheet_would_run_as_a_formula_is_neutralised(client, fresh_email):
    headers = sign_up(client, fresh_email)
    add(client, headers, type="EXPENSE", amount="1.00", category="Dining",
        occurred_on=str(date.today()), note='=HYPERLINK("http://example.com")')

    [row] = read_csv(client.get("/transactions/export", headers=headers))

    assert row["note"] == '\'=HYPERLINK("http://example.com")'


def test_the_file_never_includes_another_users_transactions(client, headers, fresh_email):
    # `headers` already holds four transactions for a different account.
    other = sign_up(client, fresh_email.replace("test-", "test-other-"))

    assert read_csv(client.get("/transactions/export", headers=other)) == []


def test_exporting_needs_a_signed_in_user(client):
    response = client.get("/transactions/export")

    assert response.status_code == 401
