"""MS-078: different kinds of users and files, checked from the backend's side.

Three situations:

  1. A brand-new user with no data at all. Every screen reads from one of the
     routes below, so each must answer with an empty result, never an error.
  2. A user with a lot of data: the 1,200-row file from MS-060
     (docs/import-samples/big-1200-rows.csv). The numbers must still add up and
     every screen must still answer quickly.
  3. Bad import files that test_import.py does not already try (it covers a
     .pdf, an empty file, bad bytes, a fake .xlsx, too many rows, too big, a
     missing column and the sample files). Each must give a clear message,
     and nothing may be saved by a file that is refused.

Not covered here, because it already is: signed-out and expired logins
(test_every_route_needs_login.py and test_auth.py), budgets at 80% and 100%
(test_warnings_and_summary.py), and one user seeing another's data
(test_two_users.py). The results are written up in
docs/test-results-scenarios.md.
"""

import time
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from scripts.make_big_import import OUTPUT_FILE, REFUSED_ROWS, build_rows
from tests.test_import import HEADER, result, upload, xlsx_bytes
from tests.test_import_big_file import GOOD_ROW_COUNT, count_in_database

A_YEAR = "start_date=2025-11-01&end_date=2026-10-31"


# 1. A BRAND-NEW USER WITH NO DATA

# Route -> what a new account should get back. Each screen shows its "nothing
# here yet" message when it sees one of these.
EMPTY_ANSWERS = {
    "/transactions": [],
    "/budgets": [],
    "/budgets/warnings": [],
    "/saving-goals": [],
    "/spending-summary/estimate": {"available": False, "months": [], "categories": []},
    "/spending-summary": {
        "available": False,
        "current_month": 0,
        "previous_month": 0,
        "percent_change": None,
        "summary": None,
    },
    f"/reports?{A_YEAR}": {
        "start_date": "2025-11-01",
        "end_date": "2026-10-31",
        "group_by": "month",
        "totals": {"income": 0, "spending": 0, "saved": 0, "net": 0},
        "categories": [],
        "trend": [],
    },
}


@pytest.mark.parametrize("route", EMPTY_ANSWERS)
def test_a_new_user_gets_an_empty_answer_not_an_error(client, signed_in, route):
    response = client.get(route, headers=signed_in)

    assert response.status_code == 200
    assert response.json() == EMPTY_ANSWERS[route]


def test_a_new_users_export_is_just_the_header_row(client, signed_in):
    response = client.get("/transactions/export", headers=signed_in)

    assert response.status_code == 200
    lines = response.text.lstrip("﻿").splitlines()
    assert lines == ["date,type,category,amount,payment_method,saving_goal,note"]


# 2. A USER WITH A LOT OF DATA


@pytest.fixture
def busy_user(client, signed_in, fresh_email):
    """A new account with the 1,200-row file imported into it."""
    body = upload(client, signed_in, Path(OUTPUT_FILE).read_bytes()).json()
    assert body["saved"] == GOOD_ROW_COUNT
    assert count_in_database(fresh_email) == GOOD_ROW_COUNT
    return signed_in


def expected_year_totals():
    """Adds up the saved rows of the big file by hand, to check the report."""
    income = Decimal("0")
    spending = Decimal("0")
    saved = Decimal("0")

    for row_number, row in enumerate(build_rows()[1:], start=2):
        if row_number in REFUSED_ROWS:
            continue
        kind, amount = row[1], Decimal(row[3])
        if kind == "INCOME":
            income += amount
        elif row[2] == "Savings":
            # Money put into savings is not spending (app/money_rules.py).
            saved += amount
        else:
            spending += amount

    return income, spending, saved


def test_a_years_report_adds_up_every_saved_row(client, busy_user):
    response = client.get(f"/reports?{A_YEAR}", headers=busy_user)
    assert response.status_code == 200
    report = response.json()

    income, spending, saved = expected_year_totals()
    assert Decimal(str(report["totals"]["income"])) == income
    assert Decimal(str(report["totals"]["spending"])) == spending
    assert Decimal(str(report["totals"]["saved"])) == saved
    assert Decimal(str(report["totals"]["net"])) == income - spending - saved

    # One point per month of the year, and the Other rows from the import
    # show up as their own category.
    assert len(report["trend"]) == 12
    assert "Other" in [row["category"] for row in report["categories"]]


def test_with_lots_of_data_every_screen_still_answers_quickly(client, busy_user):
    # Every route a screen reads from. The limit is generous on purpose so the
    # test never fails because a laptop is busy; locally each takes well under
    # a second (see docs/test-results-scenarios.md).
    routes = [
        "/transactions",
        "/budgets",
        "/budgets/warnings",
        "/saving-goals",
        "/spending-summary",
        "/spending-summary/estimate",
        f"/reports?{A_YEAR}",
        f"/reports?{A_YEAR}&group_by=day",
        "/transactions/export",
    ]

    for route in routes:
        started = time.perf_counter()
        response = client.get(route, headers=busy_user)
        seconds = time.perf_counter() - started

        assert response.status_code == 200, route
        assert seconds < 3, f"{route} took {seconds:.1f} s"


def test_with_a_years_history_the_estimate_is_available(client, busy_user):
    # The file ends in October 2026, so this only holds while October 2026 is
    # one of "the last 3 full months". Later than that there is nothing recent
    # to estimate from, which is also right.
    if not date(2026, 11, 1) <= date.today() < date(2027, 2, 1):
        pytest.skip("the big file's months are no longer recent")

    estimate = client.get("/spending-summary/estimate", headers=busy_user).json()

    assert estimate["available"] is True
    assert estimate["categories"]


# 3. BAD IMPORT FILES


def refused(client, headers, content, filename="transactions.csv"):
    """Uploads a file that should be refused; returns the message."""
    response = upload(client, headers, content, filename)
    assert response.status_code == 400
    return response.json()["detail"]


def test_an_excel_file_with_no_rows_at_all_is_called_empty(client, signed_in, fresh_email):
    assert refused(client, signed_in, xlsx_bytes([]), "empty.xlsx") == "The file is empty."
    assert count_in_database(fresh_email) == 0


def test_a_csv_of_only_blank_lines_is_called_empty(client, signed_in, fresh_email):
    assert refused(client, signed_in, "\n\n\n") == "The file is empty."
    assert refused(client, signed_in, ",,,,\n,,,,\n") == "The file is empty."
    assert count_in_database(fresh_email) == 0


def test_an_excel_file_with_the_wrong_columns_names_what_is_missing(
    client, signed_in, fresh_email
):
    content = xlsx_bytes([["Posted", "Description", "Debit"], ["2026-09-01", "Coffee", 5]])

    message = refused(client, signed_in, content, "bank.xlsx")

    assert message.startswith("Missing column(s): date, amount.")
    assert count_in_database(fresh_email) == 0


def test_an_excel_file_with_only_a_header_saves_nothing_without_complaint(client, signed_in):
    content = xlsx_bytes([["date", "type", "category", "amount"]])

    response = upload(client, signed_in, content, "header-only.xlsx")

    assert response.status_code == 200
    assert result(response.json()) == {"saved": 0, "rejected": 0, "errors": [], "changed": []}
    # Nothing was saved, so there is nothing to undo.
    assert response.json()["batch"] is None


def test_a_csv_saved_as_utf16_asks_for_utf8(client, signed_in, fresh_email):
    # Excel's "Unicode Text" option saves UTF-16, which is a common mistake.
    content = (HEADER + "2026-09-01,EXPENSE,Dining,5,,,\n").encode("utf-16")

    assert refused(client, signed_in, content) == "The CSV must be saved as UTF-8."
    assert count_in_database(fresh_email) == 0


def test_a_csv_split_by_semicolons_is_refused_with_the_expected_columns(
    client, signed_in, fresh_email
):
    # Excel in some languages separates columns with ; instead of ,
    content = "date;type;category;amount\n2026-09-01;EXPENSE;Dining;5\n"

    message = refused(client, signed_in, content)

    assert "Missing column(s)" in message
    assert "Expected: date, type, category, amount" in message
    assert count_in_database(fresh_email) == 0


def test_an_excel_file_renamed_to_csv_is_refused(client, signed_in, fresh_email):
    content = xlsx_bytes([["date", "type", "category", "amount"], ["2026-09-01", "EXPENSE", "Dining", 5]])

    assert refused(client, signed_in, content, "renamed.csv") == "The CSV must be saved as UTF-8."
    assert count_in_database(fresh_email) == 0


def test_a_file_with_no_extension_is_refused(client, signed_in):
    content = HEADER + "2026-09-01,EXPENSE,Dining,5,,,\n"

    assert refused(client, signed_in, content, "transactions") == (
        "Only .csv and .xlsx files are accepted."
    )


def test_a_capital_letter_extension_is_still_accepted(client, signed_in):
    response = upload(client, signed_in, HEADER + "2026-09-01,EXPENSE,Dining,5,,,\n", "BANK.CSV")

    assert response.json()["saved"] == 1


def test_row_mistakes_a_real_bank_file_makes_are_explained(client, signed_in):
    response = upload(
        client,
        signed_in,
        HEADER
        + "2026-09-01,EXPENSE,Dining\n"  # row 2: the line stops early
        + "2026-09-01,EXPENSE,Dining,$5.00,,,\n"  # row 3: a $ sign
        + '2026-09-01,EXPENSE,Rent,"1,250.00",,,\n'  # row 4: a thousands comma
        + "1899-12-31,EXPENSE,Dining,5,,,\n"  # row 5: a date before 1900
        + "2026-09-01,EXPENSE,Dining,5,,," + "x" * 300 + "\n",  # row 6: note too long
    )

    assert response.json()["errors"] == [
        {"row": 2, "reason": "amount: is empty"},
        {"row": 3, "reason": "amount: is not a number"},
        {"row": 4, "reason": "amount: is not a number"},
        # Named after the file's "date" column, not the database's occurred_on.
        {"row": 5, "reason": "date: Date must be on or after 1900-01-01"},
        {"row": 6, "reason": "note: is longer than 255 characters"},
    ]
    assert response.json()["saved"] == 0


# --- The NUL character (MS-064) ----------------------------------------------
# The database cannot store "\x00". Each of these used to be a 500.


def test_a_nul_character_in_a_transaction_is_refused(client, signed_in):
    body = {"type": "EXPENSE", "amount": "5.00", "category": "Dining",
            "occurred_on": str(date.today())}

    for field in ("note", "payment_method"):
        response = client.post(
            "/transactions", headers=signed_in, json={**body, field: "a\x00b"}
        )
        assert response.status_code == 422, field

    saved = client.post("/transactions", headers=signed_in, json=body).json()
    response = client.patch(
        f"/transactions/{saved['id']}", headers=signed_in, json={"note": "a\x00b"}
    )
    assert response.status_code == 422


@pytest.mark.parametrize("param", ["q", "category"])
def test_a_nul_character_in_a_search_is_refused(client, signed_in, param):
    for route in ("/transactions", "/transactions/export"):
        response = client.get(route, headers=signed_in, params={param: "a\x00b"})
        assert response.status_code == 400, route


def test_a_nul_character_in_a_bill_is_refused(client, signed_in):
    body = {"name": "Netflix", "amount": "16.99", "category": "Entertainment",
            "frequency": "MONTHLY", "next_due_on": str(date.today())}

    for field in ("name", "note"):
        response = client.post("/bills", headers=signed_in, json={**body, field: "a\x00b"})
        assert response.status_code == 422, field

    bill = client.post("/bills", headers=signed_in, json=body).json()
    response = client.patch(f"/bills/{bill['id']}", headers=signed_in, json={"name": "a\x00b"})
    assert response.status_code == 422
