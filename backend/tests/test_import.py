"""MS-027: importing transactions from a CSV or Excel file.

The file format and replies are written down in docs/api-examples.md.
Excel files are built in memory with openpyxl (see xlsx_bytes below), which is
the way to make an .xlsx test file; copy it for new Excel cases.
Every test uses a brand-new account (see conftest.py), so it sees only the
rows it imported itself.
"""

import io
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

HEADER = "date,type,category,amount,payment_method,saving_goal,note\n"


def result(body):
    """The four counts and lists every import reply has. The reply also has
    "notes" and a "batch" id (random, for undoing the import), which most
    tests are not about."""
    return {key: body[key] for key in ("saved", "rejected", "errors", "changed")}


def upload(client, headers, content, filename="transactions.csv"):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post(
        "/transactions/import",
        headers=headers,
        files={"file": (filename, content, "application/octet-stream")},
    )


def xlsx_bytes(rows):
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def saved_rows(client, headers):
    response = client.get("/transactions", headers=headers)
    assert response.status_code == 200
    return response.json()


def test_a_good_csv_saves_every_row(client, signed_in):
    response = upload(
        client,
        signed_in,
        HEADER
        + "2026-09-01,INCOME,Salary,2500.00,Bank Transfer,,September pay\n"
        + "2026-09-02,EXPENSE,Groceries,45.10,Debit,,\n",
    )

    assert response.status_code == 200
    assert result(response.json()) == {"saved": 2, "rejected": 0, "errors": [], "changed": []}
    assert len(saved_rows(client, signed_in)) == 2


def test_import_cleans_categories_like_a_typed_transaction(client, signed_in):
    upload(client, signed_in, HEADER + "2026-09-02,expense,  dining ,12.00,,,\n")

    row = saved_rows(client, signed_in)[0]
    assert row["category"] == "Dining"
    assert row["type"] == "EXPENSE"


def test_a_bad_row_is_reported_and_the_good_rows_are_still_saved(client, signed_in):
    response = upload(
        client,
        signed_in,
        HEADER
        + "2026-09-01,EXPENSE,Groceries,10.00,,,\n"
        + "2026-13-45,EXPENSE,Groceries,10.00,,,\n"
        + "2026-09-03,EXPENSE,Groceries,12.00,,,\n",
    )

    body = response.json()
    assert body["saved"] == 2
    assert body["rejected"] == 1
    # The header is row 1, so the bad line is row 3.
    assert body["errors"] == [
        {"row": 3, "reason": "date: not a valid date, use YYYY-MM-DD"}
    ]
    assert len(saved_rows(client, signed_in)) == 2


def test_each_kind_of_mistake_gets_its_own_reason(client, signed_in):
    tomorrow = date.today() + timedelta(days=1)
    response = upload(
        client,
        signed_in,
        HEADER
        + "2026-09-01,EXPENSE,Groceries,,,,\n"  # row 2: empty amount
        + "2026-09-01,EXPENSE,Groceries,-5,,,\n"  # row 3: negative
        + "2026-09-01,EXPENSE,Groceries,0,,,\n"  # row 4: zero
        + "2026-09-01,EXPENSE,Groceries,abc,,,\n"  # row 5: not a number
        + "2026-09-01,EXPENSE,Groceries,1.234,,,\n"  # row 6: 3 decimals
        + "2026-09-01,TRANSFER,Groceries,5,,,\n"  # row 7: bad type
        + "2026-09-01,EXPENSE,,5,,,\n"  # row 8: empty category
        + f"{tomorrow},EXPENSE,Groceries,5,,,\n"  # row 9: future
        + "1st Sept 2026,EXPENSE,Groceries,5,,,\n",  # row 10: not a date
    )

    reasons = {error["row"]: error["reason"] for error in response.json()["errors"]}
    assert response.json()["saved"] == 0
    assert reasons[2] == "amount: is empty"
    assert reasons[3] == "amount: must be greater than 0"
    assert reasons[4] == "amount: must be greater than 0"
    assert reasons[5] == "amount: is not a number"
    assert reasons[6] == "amount: can have at most 2 decimals"
    assert reasons[7] == "type: must be INCOME or EXPENSE"
    assert reasons[8] == "category: is empty"
    assert reasons[9] == "date cannot be in the future"
    assert reasons[10] == "date: not a valid date, use YYYY-MM-DD"
    assert saved_rows(client, signed_in) == []


def test_a_missing_column_refuses_the_whole_file(client, signed_in):
    response = upload(
        client,
        signed_in,
        "date,type,category\n2026-09-01,EXPENSE,Groceries\n",
    )

    assert response.status_code == 400
    assert "Missing column(s): amount" in response.json()["detail"]
    assert saved_rows(client, signed_in) == []


def test_column_order_and_header_capitals_do_not_matter(client, signed_in):
    response = upload(
        client,
        signed_in,
        "Amount,CATEGORY,Type,Date\n9.50,Transport,EXPENSE,2026-09-04\n",
    )

    assert response.json()["saved"] == 1


def test_extra_columns_are_ignored(client, signed_in):
    response = upload(
        client,
        signed_in,
        "date,type,category,amount,balance\n2026-09-04,EXPENSE,Transport,9.50,1000\n",
    )

    assert response.json()["saved"] == 1


def test_blank_rows_are_skipped_and_a_header_only_file_saves_nothing(client, signed_in):
    blanks = upload(
        client,
        signed_in,
        HEADER + "\n2026-09-04,EXPENSE,Transport,9.50,,,\n,,,,,,\n",
    )
    assert result(blanks.json()) == {"saved": 1, "rejected": 0, "errors": [], "changed": []}

    header_only = upload(client, signed_in, HEADER)
    assert header_only.status_code == 200
    assert result(header_only.json()) == {"saved": 0, "rejected": 0, "errors": [], "changed": []}


def test_a_csv_saved_by_excel_with_a_byte_order_mark_works(client, signed_in):
    response = upload(
        client,
        signed_in,
        ("\ufeff" + HEADER + "2026-09-04,EXPENSE,Transport,9.50,,,Café\n").encode("utf-8"),
    )

    assert response.json()["saved"] == 1
    assert saved_rows(client, signed_in)[0]["note"] == "Café"


def test_an_excel_file_works_with_real_dates_and_numbers(client, signed_in):
    content = xlsx_bytes(
        [
            ["date", "type", "category", "amount", "payment_method", "saving_goal", "note"],
            [date(2026, 9, 1), "INCOME", "Salary", 2500, "Bank Transfer", None, None],
            [date(2026, 9, 2), "EXPENSE", "Dining", 18.4, "Debit", None, "Lunch"],
            ["not a date", "EXPENSE", "Dining", 5, None, None, None],
        ]
    )

    response = upload(client, signed_in, content, "september.xlsx")

    body = response.json()
    assert body["saved"] == 2
    assert body["errors"] == [
        {"row": 4, "reason": "date: not a valid date, use YYYY-MM-DD"}
    ]
    amounts = sorted(row["amount"] for row in saved_rows(client, signed_in))
    assert amounts == [18.4, 2500]


def test_an_excel_amount_with_float_noise_is_read_as_excel_shows_it(client, signed_in):
    # 10 * 1.13 is what a formula like =A1*1.13 stores: 11.299999999999999.
    # Excel shows 11.30, so the row must not be refused for its decimals.
    # A real third decimal is still refused.
    content = xlsx_bytes(
        [
            ["date", "type", "category", "amount"],
            [date(2026, 9, 2), "EXPENSE", "Dining", 10 * 1.13],
            [date(2026, 9, 3), "EXPENSE", "Dining", 12.345],
        ]
    )

    body = upload(client, signed_in, content, "formulas.xlsx").json()

    assert body["saved"] == 1
    assert body["errors"] == [{"row": 3, "reason": "amount: can have at most 2 decimals"}]
    assert saved_rows(client, signed_in)[0]["amount"] == 11.3


def test_an_identical_row_earlier_in_the_file_is_saved_and_said_so(client, signed_in):
    response = upload(
        client,
        signed_in,
        HEADER
        + "2026-09-04,EXPENSE,Dining,9.50,,,Lunch\n"
        + "2026-09-04,EXPENSE,Dining,9.50,,,Lunch\n"
        # Same except the note, so it is a different transaction.
        + "2026-09-04,EXPENSE,Dining,9.50,,,Dinner\n",
    )

    # Two equal rows in one file are two real purchases (two bus fares on
    # one day), so both are saved. The second is mentioned, never silent.
    body = response.json()
    assert body["saved"] == 3
    assert body["errors"] == []
    assert body["changed"] == [
        {"row": 3, "change": "same as row 2 in this file, saved anyway"}
    ]


def test_importing_the_same_file_twice_saves_nothing_the_second_time(client, signed_in):
    content = HEADER + "2026-09-04,EXPENSE,Dining,9.50,,,Lunch\n"

    first = upload(client, signed_in, content).json()
    second = upload(client, signed_in, content).json()

    assert first["saved"] == 1
    assert second["saved"] == 0
    assert second["errors"] == [
        {"row": 2, "reason": "duplicate of an existing transaction"}
    ]
    assert len(saved_rows(client, signed_in)) == 1


def test_a_row_can_be_put_toward_one_of_my_own_goals_by_name(client, signed_in):
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Emergency Fund", "target_amount": "1000.00", "target_date": "2099-12-31"},
    )
    assert goal.status_code == 201

    response = upload(
        client,
        signed_in,
        HEADER + "2026-09-04,EXPENSE,Savings,100.00,,emergency fund,Top up\n",
    )

    assert response.json()["saved"] == 1
    assert saved_rows(client, signed_in)[0]["savings_goal_id"] == goal.json()["id"]


def test_a_goal_name_that_does_not_exist_is_refused(client, signed_in):
    response = upload(
        client,
        signed_in,
        HEADER + "2026-09-04,EXPENSE,Savings,100.00,,Nope,\n",
    )

    assert response.json()["errors"] == [
        {"row": 2, "reason": "saving_goal: no goal with this name"}
    ]


def test_another_users_goal_cannot_be_used(client, signed_in, second_user):
    client.post(
        "/saving-goals",
        headers=second_user,
        json={"name": "Their Secret Goal", "target_amount": "1000.00", "target_date": "2099-12-31"},
    )

    response = upload(
        client,
        signed_in,
        HEADER + "2026-09-04,EXPENSE,Savings,100.00,,Their Secret Goal,\n",
    )

    assert response.json()["saved"] == 0
    assert response.json()["errors"][0]["reason"] == "saving_goal: no goal with this name"


def test_only_an_expense_can_go_to_a_goal(client, signed_in):
    client.post(
        "/saving-goals",
        headers=signed_in,
        json={"name": "Emergency Fund", "target_amount": "1000.00", "target_date": "2099-12-31"},
    )

    response = upload(
        client,
        signed_in,
        HEADER + "2026-09-04,INCOME,Gift,100.00,,Emergency Fund,\n",
    )

    assert response.json()["saved"] == 0
    assert "Only EXPENSE" in response.json()["errors"][0]["reason"]


def test_imported_rows_belong_to_the_importer_only(client, signed_in, second_user):
    upload(client, signed_in, HEADER + "2026-09-04,EXPENSE,Dining,9.50,,,\n")

    assert len(saved_rows(client, signed_in)) == 1
    assert saved_rows(client, second_user) == []


def test_an_exported_file_can_be_imported_again(client, signed_in, second_user):
    # A note starting with "=" is escaped by the export; import must undo that.
    client.post(
        "/transactions",
        headers=signed_in,
        json={
            "type": "EXPENSE",
            "amount": "12.50",
            "category": "Dining",
            "occurred_on": "2026-09-04",
            "note": "=1+1",
        },
    )
    exported = client.get("/transactions/export", headers=signed_in)
    assert exported.status_code == 200

    response = upload(client, second_user, exported.content)

    assert response.json()["saved"] == 1
    row = saved_rows(client, second_user)[0]
    assert row["note"] == "=1+1"
    assert row["amount"] == 12.5


def test_import_needs_a_signed_in_user(client):
    response = client.post(
        "/transactions/import",
        files={"file": ("t.csv", HEADER.encode(), "text/csv")},
    )

    assert response.status_code == 401


def test_files_that_cannot_be_used_are_refused_with_a_clear_message(client, signed_in):
    wrong_type = upload(client, signed_in, HEADER, "transactions.pdf")
    assert wrong_type.status_code == 400
    assert wrong_type.json()["detail"] == "Only .csv and .xlsx files are accepted."

    empty = upload(client, signed_in, b"")
    assert empty.status_code == 400
    assert empty.json()["detail"] == "The file is empty."

    not_utf8 = upload(client, signed_in, b"date,type\n\xff\xfe\xfa")
    assert not_utf8.status_code == 400
    assert "UTF-8" in not_utf8.json()["detail"]

    fake_excel = upload(client, signed_in, b"this is not a zip file", "fake.xlsx")
    assert fake_excel.status_code == 400
    assert fake_excel.json()["detail"] == "The file could not be read as Excel."


def test_a_file_with_too_many_rows_is_refused(client, signed_in):
    rows = "2026-09-04,EXPENSE,Dining,9.50,,,\n" * 5001

    response = upload(client, signed_in, HEADER + rows)

    assert response.status_code == 400
    assert "more than 5000 rows" in response.json()["detail"]
    assert saved_rows(client, signed_in) == []


def test_a_file_that_is_too_big_is_refused(client, signed_in):
    response = upload(client, signed_in, b"x" * (2 * 1024 * 1024 + 1))

    assert response.status_code == 400
    assert response.json()["detail"] == "The file is larger than 2 MB."


# The sample files in docs/import-samples/ are what the team uses to try the
# import by hand, so they are tested too: what each one should do is written here.
SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "import-samples"


def test_sample_good_files_import_completely(client, signed_in, second_user):
    csv_result = upload(client, signed_in, (SAMPLES / "demo-good.csv").read_bytes())
    assert result(csv_result.json()) == {"saved": 8, "rejected": 0, "errors": [], "changed": []}

    xlsx_result = upload(
        client, second_user, (SAMPLES / "demo-good.xlsx").read_bytes(), "demo-good.xlsx"
    )
    assert result(xlsx_result.json()) == {"saved": 5, "rejected": 0, "errors": [], "changed": []}


def test_sample_file_with_mistakes_reports_each_bad_row(client, signed_in):
    body = upload(client, signed_in, (SAMPLES / "demo-with-mistakes.csv").read_bytes()).json()

    # Rows 2 and 3 are good. Rows 10 and 11 are copies of row 3: both are
    # saved, and both are listed as "same as row 3".
    assert body["saved"] == 4
    assert {e["row"] for e in body["errors"]} == {4, 5, 6, 7, 8, 9, 12}
    assert [c["row"] for c in body["changed"]] == [10, 11]


def test_sample_file_with_wrong_columns_is_refused(client, signed_in):
    response = upload(client, signed_in, (SAMPLES / "demo-wrong-columns.csv").read_bytes())

    assert response.status_code == 400
    assert "Missing column(s): date, amount" in response.json()["detail"]


# demo-story.csv is the file used in the professor demo (a student's August to
# October). It must import cleanly, and the demo then imports it again and
# imports demo-with-mistakes.csv on top, so those two steps are tested here.
def test_demo_story_imports_cleanly_and_a_second_import_saves_nothing(client, signed_in):
    story = (SAMPLES / "demo-story.csv").read_bytes()

    first = upload(client, signed_in, story).json()
    assert result(first) == {"saved": 39, "rejected": 0, "errors": [], "changed": []}

    second = upload(client, signed_in, story).json()
    assert second["saved"] == 0
    assert second["rejected"] == 39

    # The mistakes file behaves the same on top of the story as on its own.
    mistakes = upload(
        client, signed_in, (SAMPLES / "demo-with-mistakes.csv").read_bytes()
    ).json()
    assert mistakes["saved"] == 4
    assert mistakes["rejected"] == 7


def test_a_quote_that_is_never_closed_refuses_the_file(client, signed_in):
    # Before the fix the open quote swallowed the line break and row 3, and
    # row 2 was saved with "Lunch\n2026-09-03,..." as its note.
    response = upload(
        client,
        signed_in,
        HEADER
        + '2026-09-02,EXPENSE,Dining,12.00,,,"Lunch\n'
        + "2026-09-03,EXPENSE,Groceries,30.00,,,\n",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        'Row 2 has a quote (") that is never closed, '
        "so the file could not be read. Nothing was imported."
    )
    assert saved_rows(client, signed_in) == []


def test_a_nul_character_refuses_the_file_instead_of_crashing(client, signed_in):
    response = upload(
        client, signed_in, HEADER + "2026-09-02,EXPENSE,Dining,12.00,,,Lun\x00ch\n"
    )

    assert response.status_code == 400
    assert "NUL character" in response.json()["detail"]
    assert saved_rows(client, signed_in) == []


def test_a_closed_quote_may_still_hold_a_line_break(client, signed_in):
    response = upload(
        client,
        signed_in,
        HEADER + '2026-09-02,EXPENSE,Dining,12.00,,,"Lunch\nwith Sam"\n',
    )

    assert response.json()["saved"] == 1
    assert saved_rows(client, signed_in)[0]["note"] == "Lunch\nwith Sam"
