# MS-060 — Importing a big file (1,200 rows)

A user imports a year of bank history in one go. The question: does the import
still save every good row, and still tell the user exactly which rows were
wrong and why?

Test file: [`docs/import-samples/big-1200-rows.csv`](import-samples/big-1200-rows.csv),
made by [`backend/scripts/make_big_import.py`](../backend/scripts/make_big_import.py).
Tests: [`backend/tests/test_import_big_file.py`](../backend/tests/test_import_big_file.py).
Run with `cd backend && pytest tests/test_import_big_file.py`.

To make the file again after changing the script: `cd backend && python -m scripts.make_big_import`.
A test fails if the file and the script ever disagree.

---

## The file

1,200 rows, November 2025 to October 2026 (100 a month), with categories from
the fixed list. Twenty rows are wrong on purpose, four of each kind, spread
through the whole file rather than bunched at the top:

| Mistake | Rows | What the import should do |
|---------|------|---------------------------|
| Bad date (`2026-02-30`) | 57, 333, 702, 1150 | Refuse: `date: not a valid date, use YYYY-MM-DD` |
| Empty amount | 88, 410, 809, 1199 | Refuse: `amount: is empty` |
| Negative amount | 120, 505, 900, 1201 | Refuse: `amount: must be greater than 0` |
| Exact copy of the row above | 200, 600, 1000, 1100 | Refuse: `duplicate of row N in this file` |
| Unknown category (`Pet Food`) | 250, 650, 950, 1050 | Save as **Other**, listed under `changed` |

Row numbers count the header as row 1, the way a spreadsheet does, so a user
can go straight to the line.

## Results

**4 tests, all passing.**

| Check | Expected | Result |
|-------|----------|--------|
| CSV: rows saved | 1,184 (1,200 − 16 refused) | pass |
| CSV: refused rows | All 16, each with its row number and reason, in row order | pass |
| CSV: `changed` | The 4 Pet Food rows, saved as Other | pass |
| Same rows as an `.xlsx` file | Exactly the same reply | pass |
| Importing the file a second time | Nothing new saved; the real mistakes keep their own reason, not "duplicate" | pass |
| The committed CSV matches the script | Same text | pass |

### Speed

Measured on a laptop against the local test database, three runs each. The
issue's limit is 10 seconds; the test uses the same limit so it never fails
just because a machine is busy.

| Import | Size | Time |
|--------|------|------|
| `big-1200-rows.csv` | 63 KB | 0.13 – 0.23 s |
| The same rows as `.xlsx` | 41 KB | 0.26 – 0.53 s |

The import checks every row first and then saves all the good rows in a single
database insert, which is why the size of the file hardly matters.

## Not covered here

* **The results table on the Import panel** (stays usable, scrolls, no freeze)
  is a frontend check and has to be tried in the browser with this file.
* Speed against Neon will be slower than locally because every query crosses
  the internet; that is measured under MS-061.

No bugs were found in the big-file import itself.
