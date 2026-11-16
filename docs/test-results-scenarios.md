# MS-078 — Different users and edge cases

The app has to behave for a brand-new user with nothing in it, for a user
with a year of history, and when someone uploads the wrong kind of file. This
page records what was checked, how, and the result.

Tests: [`backend/tests/test_edge_cases.py`](../backend/tests/test_edge_cases.py)
(plus the existing tests named below). Run with
`cd backend && pytest tests/test_edge_cases.py`.

**21 tests, all passing.** Whole suite afterwards: **356 passing.**

**Status key:** pass, fail, or *not run* (needs the app in a browser, or the
feature is not built yet).

---

## 1. Brand-new user

Every screen reads from one of these routes, so if they all answer with an
empty result the screens can show their "nothing here yet" message.

| Route | New user gets | Result |
|-------|---------------|--------|
| `/transactions`, `/budgets`, `/budgets/warnings`, `/saving-goals` | `[]` | pass |
| `/spending-summary` | `available: false`, totals 0, no summary | pass |
| `/spending-summary/estimate` | `available: false`, no months | pass |
| `/reports` for a year | totals 0, no categories, no trend | pass |
| `/transactions/export` | a file with only the header row | pass |
| Each page shows its empty state and next step | — | *not run* (browser) |
| Alerts say "all caught up" | — | *not run* (alerts not built yet) |

## 2. User with 1,200 transactions

A new account with the MS-060 file imported (1,184 rows saved). See
[test-results-import-big-file.md](test-results-import-big-file.md) for the
import itself.

| Check | Expected | Result |
|-------|----------|--------|
| A year's report | Income, spending and net equal the rows added up by hand; 12 months in the trend; Other appears | pass |
| Estimate | Available, with categories | pass |
| Every read route answers | 200, each under 3 s (the test's limit) | pass |

Measured locally, slowest of three calls:

| Route | Time |
|-------|------|
| `/transactions` (all 1,184 rows) | 275 ms |
| `/reports`, grouped by day | 34 ms |
| `/transactions/export` | 27 ms |
| `/reports`, grouped by month | 20 ms |
| everything else | under 20 ms |

The list of all transactions is the slowest because it sends every row at
once; paging it is MS-100. The ring and the lists in the browser are *not run*.

## 3. Bad import files

`test_import.py` already covers: a `.pdf`, an empty file, bytes that are not
UTF-8, a fake `.xlsx`, more than 5,000 rows, more than 2 MB, a missing column,
and the sample files in `docs/import-samples/` (each bad row of
`demo-with-mistakes.csv` gets its own reason). These were added:

| File | Expected | Result |
|------|----------|--------|
| `.xlsx` with no rows at all | "The file is empty." | pass |
| CSV of only blank lines or commas | "The file is empty." | pass |
| `.xlsx` with a bank's own columns | "Missing column(s): date, type, category, amount." | pass |
| `.xlsx` with only a header | Saved 0, no errors | pass |
| CSV saved as UTF-16 (Excel "Unicode Text") | "The CSV must be saved as UTF-8." | pass |
| CSV split by `;` (Excel in some languages) | Missing columns, with the expected list | pass |
| An `.xlsx` renamed to `.csv` | Refused | pass |
| A file with no extension | "Only .csv and .xlsx files are accepted." | pass |
| `BANK.CSV` (capital letters) | Accepted | pass |
| A line that stops early | `amount: is empty` | pass |
| `$5.00` or `"1,250.00"` | `amount: is not a number` | pass |
| A date before 1900 | `date: Date must be on or after 1900-01-01` | pass, **after the fix below** |
| A note over 255 characters | `note: is longer than 255 characters` | pass |

Every refused file was checked to have saved nothing.

## 4. Covered elsewhere or not yet testable

| Scenario | Where | Result |
|----------|-------|--------|
| Over-budget month: warning, exceeded | `test_warnings_and_summary.py` (80% and 100% boundaries) | pass |
| Over-budget month: ring red, alert high, tip shown | — | *not run* (ring, alerts and tips not built yet) |
| Bill overdue then paid | — | *not run* (bills not built yet) |
| Phone-size walk-through of every page | — | *not run* (browser) |
| Signed out on every address | `test_every_route_needs_login.py` (API answers 401) | pass |
| Expired login | `test_auth.py` (`test_an_expired_token_is_refused`) | pass |
| One user never sees another's data | `test_two_users.py` | pass |

---

## Bug found and fixed

**An import mistake named the database column instead of the file's column.**

A row dated before 1900 was refused with
`occurred_on: Date must be on or after 1900-01-01`. The user's file has no
`occurred_on` column; it is called `date`. Every other date mistake (a bad
format, a future date) already says "date", so this one message was the odd
one out.

The fix, in `app/imports.py` (`_reason_from`): when the field is
`occurred_on`, call it `date`. The test above now expects
`date: Date must be on or after 1900-01-01`.

No other bugs were found.
