# MS-077 — Do the numbers agree with each other?

Every total the app shows is worked out from the same `transactions` table:
a budget's "spent", a goal's "saved", the report's totals, categories and
trend. If any of them disagree, a user sees two different answers to the same
question. This is what was compared, on what data, and what was found.

Tests: [`backend/tests/test_consistency.py`](../backend/tests/test_consistency.py)
(16 tests). Run with `cd backend && pytest tests/test_consistency.py`.

Checked on 2026-11-15, on `main` at `8146fe4`.

---

## How

Each number the API shows is compared with a sum written **by hand in SQL**,
straight from `transactions`. The app's own views (`budget_progress`,
`savings_goal_progress`) are not used for the expected value, or the check
would only compare a view with itself.

It ran twice on a local copy, against the two demo accounts:

| Data | Alex | Priya |
|------|------|-------|
| `seed-data.sql` | 47 transactions, 6 budgets, 4 goals, 7 contributions, Sep 1 – Nov 15 | 3 transactions, 1 budget, 1 goal |
| After `scripts/reset_demo.py` (the demo-day state) | 32 transactions, 4 budgets, 4 goals, 4 contributions, Aug 1 – Nov 11 | 4 transactions, 1 budget, 1 goal, 1 contribution |

`reset_demo.py` was pointed at the local test database
(`DEMO_DATABASE_URL=postgresql://…@localhost…`), never at Neon.

---

## Results

| # | Check (from #83) | Seed data | Demo-day data |
|---|------------------|-----------|---------------|
| 1 | Every budget's `spent_amount` equals the sum of that category's expenses in its month (and `remaining = limit − spent`) | pass | pass |
| 2 | Every goal's `saved_amount` equals the sum of the transactions linked to it (and `remaining = target − saved`) | pass | pass |
| 3 | Paying a bill (MS-097) shows up in budget progress for its category | **not built yet** | |
| 4 | "Left to spend this month" (MS-103) equals income − expenses − unpaid bills due before month end | **not built yet** | |
| 5 | Report: `totals` = sum of `categories` = sum of `trend`, for income and spending, grouped by day, week and month; and `totals` equal the hand-written sum; `net = income − spending` | pass | pass |
| 5b | A month's report spending per category equals that month's budget `spent_amount` (the same question asked two ways) | pass | pass |
| 6a | Deleting a goal leaves its transactions, with no goal | pass | |
| 6b | Deleting a user removes every row of theirs, in every table that has a `user_id` | pass locally; **fails where change 002 ran**, see below | |

Check 6 uses fresh accounts, so it does not depend on the data set.

### Can these checks fail?

A check that cannot fail proves nothing, so the app was broken on purpose
twice and the tests run again (then put back):

| Break | Caught by |
|-------|-----------|
| The budget API adds one cent to `spent_amount` | checks 1 and 5b, for both users |
| The report's trend skips the last day of the range | check 5, for both users and all three groupings |

---

## Mismatch found

### Copied budgets outlive their user — #144 (`bug`, `P2`)

Change `002_budgets_cover_whole_months.sql` moves budgets that collide under
the one-per-month rule into `budgets_replaced_by_month_rule`. That table is
made with `LIKE budgets`, which never copies foreign keys, so its rows are
not removed with their user.

Reproduced on a throwaway local database with the table made exactly as 002
makes it: after deleting Priya, `budgets` and `transactions` had 0 of her
rows, `budgets_replaced_by_month_rule` still had 1.

It only affects a database where 002 ran **and** found collisions; local
copies built from `schema.sql` do not have the table at all. It matters for
"Delete my account and all my data" (MS-093). Left to the owner of 002 and
MS-093, as the issue suggests possible fixes.

`test_deleting_a_user_leaves_nothing_of_theirs` lists every table with a
`user_id` column instead of naming the known ones, so any such table on a
test database, today or later, makes it fail.

---

## Still to check

Add these to `test_consistency.py` when the features are merged:

* **Bills (MS-097, #123):** mark a bill paid, then its category's budget
  `spent_amount` goes up by exactly the bill's amount, and the new
  transaction is in the list and the export.
* **Left to spend (MS-103, #129):** equals income − expenses − unpaid bills
  due before the month ends, by hand in SQL, for both demo accounts.
* **Delete my account (MS-093, #107):** run check 6b through the real route
  instead of a SQL `DELETE`.
