"""MS-060: importing a big file (1,200 rows) still works, and still reports
every mistake clearly.

The file is docs/import-samples/big-1200-rows.csv, made by
scripts/make_big_import.py: a year of transactions with 20 deliberately bad
rows spread through it. The script also lists which rows are bad and what the
reply should say about each one (BAD_ROWS), so these tests compare the
import's reply with that list instead of repeating it here.

Expected result: 1,188 saved, 12 refused (each with its row number and
reason), 4 saved as Other and listed under "changed".

Every test uses a brand-new account, so it sees only what it imported itself.
The rows are counted straight in the database, so these tests do not depend on
how the transactions list pages its results.
"""

import time
from pathlib import Path

from sqlalchemy import text

from app.database import SessionLocal
from scripts.make_big_import import (
    CHANGED_ROWS,
    OUTPUT_FILE,
    REFUSED_ROWS,
    ROW_COUNT,
    build_rows,
    to_csv,
)
from tests.test_import import upload, xlsx_bytes  # noqa: F401

GOOD_ROW_COUNT = ROW_COUNT - len(REFUSED_ROWS)  # 1,200 - 12 = 1,188

# The issue asks for an answer in under 10 seconds on a laptop. It is far
# faster than that in practice (see docs/test-results-import-big-file.md),
# so this limit only fails if something becomes badly slow.
TIME_LIMIT_SECONDS = 10


def count_in_database(email, category=None):
    """How many transactions this user has, read straight from the database."""
    query = """
        SELECT COUNT(*)
        FROM transactions t
        JOIN users u ON u.id = t.user_id
        WHERE u.email = :email
    """
    params = {"email": email}
    if category is not None:
        query += " AND t.category = :category"
        params["category"] = category

    db = SessionLocal()
    try:
        return db.execute(text(query), params).scalar()
    finally:
        db.close()


def expected_errors():
    return [{"row": row, "reason": reason} for row, reason in sorted(REFUSED_ROWS.items())]


def expected_changes():
    return [{"row": row, "change": change} for row, change in sorted(CHANGED_ROWS.items())]


def test_the_committed_sample_file_matches_the_script():
    # If someone edits the script but forgets to run it again (or edits the
    # CSV by hand), the file and the expected answers would drift apart.
    assert Path(OUTPUT_FILE).read_text(encoding="utf-8") == to_csv(build_rows())


def test_a_1200_row_csv_saves_the_good_rows_and_reports_every_bad_one(
    client, signed_in, fresh_email
):
    started = time.perf_counter()
    response = upload(client, signed_in, Path(OUTPUT_FILE).read_bytes(), "big-1200-rows.csv")
    seconds = time.perf_counter() - started

    assert response.status_code == 200
    body = response.json()

    # Every good row is saved in one go...
    assert body["saved"] == GOOD_ROW_COUNT
    assert count_in_database(fresh_email) == GOOD_ROW_COUNT

    # ...and every bad row is listed, with the right row number and reason,
    # in row order, and nothing else is listed.
    assert body["rejected"] == len(REFUSED_ROWS)
    assert body["errors"] == expected_errors()

    # The unknown categories are not lost: saved as Other, and said so.
    assert body["changed"] == expected_changes()
    unknown_categories = [c for c in CHANGED_ROWS.values() if "saved as Other" in c]
    assert count_in_database(fresh_email, "Other") == len(unknown_categories)

    assert seconds < TIME_LIMIT_SECONDS, f"import took {seconds:.1f} s"


def test_the_same_1200_rows_as_an_excel_file_give_the_same_answer(
    client, signed_in, fresh_email
):
    # Built in memory from the same rows, so nothing large is committed.
    content = xlsx_bytes(build_rows())

    started = time.perf_counter()
    response = upload(client, signed_in, content, "big-1200-rows.xlsx")
    seconds = time.perf_counter() - started

    body = response.json()
    assert body["saved"] == GOOD_ROW_COUNT
    assert body["errors"] == expected_errors()
    assert body["changed"] == expected_changes()
    assert count_in_database(fresh_email) == GOOD_ROW_COUNT
    assert seconds < TIME_LIMIT_SECONDS, f"import took {seconds:.1f} s"


def test_importing_the_big_file_twice_saves_nothing_new(client, signed_in, fresh_email):
    content = Path(OUTPUT_FILE).read_bytes()
    upload(client, signed_in, content)

    second = upload(client, signed_in, content).json()

    # Every row is now either a mistake or already saved, so nothing is added.
    assert second["saved"] == 0
    assert second["rejected"] == ROW_COUNT
    assert count_in_database(fresh_email) == GOOD_ROW_COUNT

    # The real mistakes keep their own reason; they are not hidden behind
    # "duplicate".
    reasons = {error["row"]: error["reason"] for error in second["errors"]}
    for row in (57, 88, 120):
        assert reasons[row] == REFUSED_ROWS[row]
    assert reasons[2] == "duplicate of an existing transaction"
