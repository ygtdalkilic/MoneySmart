"""Writes docs/import-samples/big-1200-rows.csv, the big import test file (MS-060).

A year of bank history: 1,200 rows from November 2025 to October 2026, with
categories from the fixed list (app/categories.py). Twenty of the rows are
deliberately wrong, four of each kind, so we can check that a big import still
reports every mistake on the right row:

  - bad date          -> refused, "date: not a valid date, use YYYY-MM-DD"
  - empty amount      -> refused, "amount: is empty"
  - negative amount   -> refused, "amount: must be greater than 0"
  - exact duplicate   -> saved, and listed as "same as row N in this file,
                         saved anyway" (two equal rows in one file are two
                         real purchases; see MS-118)
  - unknown category  -> saved as Other, listed under "changed"

So importing the file should save 1,188 rows, refuse 12 and mention 8.
The same file is used for the search/paging (MS-100) and speed (MS-061) checks.

The rows are made the same way every time (no randomness), so the row numbers
in BAD_ROWS stay true. tests/test_import_big_file.py imports build_rows() and
checks the reply against BAD_ROWS.

Run from backend/:  python -m scripts.make_big_import
"""

import csv
import io
from datetime import date
from pathlib import Path

OUTPUT_FILE = (
    Path(__file__).resolve().parents[2] / "docs" / "import-samples" / "big-1200-rows.csv"
)

HEADER = ["date", "type", "category", "amount", "payment_method", "saving_goal", "note"]

ROW_COUNT = 1200

# The 12 months the file covers, oldest first. All in the past, because the
# app refuses a transaction dated in the future.
MONTHS = [(2025, 11), (2025, 12)] + [(2026, month) for month in range(1, 11)]

# A typical month for a student: (type, category, note, base amount).
# The amount is varied a little per row below, so rows are not all the same.
TYPICAL_ROWS = [
    ("EXPENSE", "Groceries", "Groceries", 45),
    ("EXPENSE", "Dining", "Lunch", 14),
    ("EXPENSE", "Transport", "Bus pass top-up", 20),
    ("EXPENSE", "Entertainment", "Movie", 16),
    ("EXPENSE", "Shopping", "Clothes", 35),
    ("EXPENSE", "Health", "Pharmacy", 12),
    ("EXPENSE", "Dining", "Coffee", 5),
    ("EXPENSE", "Groceries", "Snacks", 9),
    ("EXPENSE", "Utilities", "Phone bill", 40),
    ("INCOME", "Freelance", "Tutoring", 60),
]

PAYMENT_METHODS = ["Debit", "Credit Card", "Cash", "Bank Transfer"]

# Row number in the file (the header is row 1) -> what should happen to it.
# Spread out over the whole file on purpose, not bunched at the top.
BAD_ROWS = {
    57: ("bad date", "date: not a valid date, use YYYY-MM-DD"),
    333: ("bad date", "date: not a valid date, use YYYY-MM-DD"),
    702: ("bad date", "date: not a valid date, use YYYY-MM-DD"),
    1150: ("bad date", "date: not a valid date, use YYYY-MM-DD"),
    88: ("empty amount", "amount: is empty"),
    410: ("empty amount", "amount: is empty"),
    809: ("empty amount", "amount: is empty"),
    1199: ("empty amount", "amount: is empty"),
    120: ("negative amount", "amount: must be greater than 0"),
    505: ("negative amount", "amount: must be greater than 0"),
    900: ("negative amount", "amount: must be greater than 0"),
    1201: ("negative amount", "amount: must be greater than 0"),
    200: ("duplicate", "same as row 199 in this file, saved anyway"),
    600: ("duplicate", "same as row 599 in this file, saved anyway"),
    1000: ("duplicate", "same as row 999 in this file, saved anyway"),
    1100: ("duplicate", "same as row 1099 in this file, saved anyway"),
    # Not refused: saved as Other and listed under "changed".
    250: ("unknown category", 'category "Pet Food" is not on the category list, saved as Other'),
    650: ("unknown category", 'category "Pet Food" is not on the category list, saved as Other'),
    950: ("unknown category", 'category "Pet Food" is not on the category list, saved as Other'),
    1050: ("unknown category", 'category "Pet Food" is not on the category list, saved as Other'),
}

# Rows that are saved but mentioned in the reply's "changed" list, as opposed
# to rows that are refused.
SAVED_WITH_A_NOTE = {"unknown category", "duplicate"}

REFUSED_ROWS = {row: reason for row, (kind, reason) in BAD_ROWS.items() if kind not in SAVED_WITH_A_NOTE}
CHANGED_ROWS = {row: reason for row, (kind, reason) in BAD_ROWS.items() if kind in SAVED_WITH_A_NOTE}


def _good_row(index: int) -> list[str]:
    """Row `index` (0, 1, 2, ...) of a normal year. 100 rows per month."""
    year, month = MONTHS[index // 100]
    day = (index % 28) + 1
    kind, category, note, base = TYPICAL_ROWS[index % len(TYPICAL_ROWS)]

    # A different amount for every row (base plus 0.01 per row), so no two
    # good rows are ever duplicates of each other by accident.
    amount = f"{base + index * 0.01:.2f}"

    return [
        date(year, month, day).isoformat(),
        kind,
        category,
        amount,
        PAYMENT_METHODS[index % len(PAYMENT_METHODS)],
        "",
        note,
    ]


def build_rows() -> list[list[str]]:
    """The header plus 1,200 data rows, with the bad rows from BAD_ROWS."""
    rows = [HEADER]

    for index in range(ROW_COUNT):
        row_number = index + 2  # the header is row 1
        row = _good_row(index)

        kind = BAD_ROWS.get(row_number, (None, None))[0]
        if kind == "bad date":
            row[0] = "2026-02-30"  # looks right, but February has no 30th
        elif kind == "empty amount":
            row[3] = ""
        elif kind == "negative amount":
            row[3] = "-" + row[3]
        elif kind == "duplicate":
            row = list(rows[-1])  # an exact copy of the row above
        elif kind == "unknown category":
            row[1] = "EXPENSE"
            row[2] = "Pet Food"
            row[6] = "Pet food"

        rows.append(row)

    return rows


def to_csv(rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue()


if __name__ == "__main__":
    OUTPUT_FILE.write_text(to_csv(build_rows()), encoding="utf-8")
    print(f"Wrote {ROW_COUNT} rows ({len(BAD_ROWS)} deliberately bad) to {OUTPUT_FILE}")
