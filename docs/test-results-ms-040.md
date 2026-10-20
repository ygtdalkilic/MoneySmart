# MS-040 — Testing budget warnings and the spending summary

Four situations had to be checked before the demo: a budget at **exactly 80%**,
a budget at **exactly 100%**, the **summary service being down**, and a **user
with no data**. This is what was run, what passed, and the one bug it found.

Tests: [`backend/tests/test_warnings_and_summary.py`](../backend/tests/test_warnings_and_summary.py)
Run with `cd backend && pytest tests/test_warnings_and_summary.py`.

---

## Results

**17 tests, all passing.** Whole suite afterwards: **183 passing.**

### 1. Exactly 80% — the warning threshold

Every budget in these tests is $100, so a dollar is a percent.

| Spent | Expected | Result |
|-------|----------|--------|
| $80.00 of $100, warns at 80% | `WARNING`, and in the warnings list | pass |
| $79.99 of $100 | `OK`, and absent from the list | pass |
| $50.00 of $100, warns at 50% | `WARNING` — the boundary follows the budget's own setting | pass |

The $79.99 case is the one that matters. It displays as "80%" because the
screen rounds, so a status computed from the rounded percentage would warn a
cent early. `app/budgets.py` compares the exact amounts instead
(`spent_amount * 100 >= amount * alert_threshold_percent`), and this test is
what stops anyone "simplifying" it back.

### 2. Exactly 100% — the limit

| Spent | Expected | Result |
|-------|----------|--------|
| $100.00 of $100 | `EXCEEDED`, remaining $0.00 (BR7) | pass |
| $99.99 of $100 | `WARNING` — a cent is still a cent | pass |
| $120.00 of $100 | `EXCEEDED`, remaining −$20.00 | pass |
| One of each | Over-limit budgets listed before merely-warning ones | pass |

### 3. The summary service down

Simulated with a database session whose queries fail, which is how an
unreachable database actually behaves: SQLAlchemy connects lazily, so the
session is handed over fine and the failure arrives on the first query.

| Situation | Expected | Result |
|-----------|----------|--------|
| The summary's own query fails | 503 and a readable sentence | pass, **after the fix below** |
| The estimate's query fails | 503 and a readable sentence | pass, after the fix |
| The message a user reads | No SQL, driver name or connection string in it | pass |
| The rest of the app while the summary is down | Budgets and transactions still answer 200 | pass |
| The whole database unreachable | 503 from every protected route, not 500 | pass, after the fix |

### 4. A user with no data

| Situation | Expected | Result |
|-----------|----------|--------|
| A new account's warnings | `[]` | pass |
| A new account's summary | `available: false`, `summary: null`, totals 0 | pass |
| A new account's estimate | `available: false`, no categories | pass |
| Budgets set but nothing spent | `OK`, and not in the warnings list | pass |
| Signed out | 401 from all three routes | pass |

---

## Bug found and fixed

**A database failure gave a bare 500 instead of a message.**

MS-034 says that if the summary service is down the user gets a friendly
message, not an error. The frontend did its part — `SpendingSummaryCard` shows
"Your spending summary isn't available right now" for any failure — but the
backend did not. A `SQLAlchemyError` escaped the route handler, so:

* the API answered **500 Internal Server Error** with no usable body,
* a stack trace went into the logs for a case we *expect* on free hosting
  (Neon sleeps, the connection drops), and
* anyone trying the endpoint in `/docs` saw an unhandled crash.

Reproduced before fixing: the exception propagated out of the request entirely.

**The fix,** in two places:

* `app/spending_summary.py` — both routes wrap their queries in
  `_unavailable_instead_of_crashing()`, which turns a `SQLAlchemyError` into a
  **503** with
  *"The spending summary is unavailable right now. Please try again in a moment."*
  This matches how `/health/db` already reports the same situation.
* `app/security.py` — `get_current_user` does the same for the query that loads
  the signed-in user. Every protected route depends on it, so when the database
  is down the whole API now answers 503 with a sentence instead of 500 with a
  trace.

503 is the right status rather than a 200 carrying `available: false`: the
frontend already separates "could not fetch" ("isn't available right now") from
"nothing to compare yet" ("No summary yet"), and those are different messages.
Reporting a failure as success would collapse them and hide real outages.

No other bugs were found: the 80% and 100% boundaries were already correct, and
an empty account was already handled.

---

## Note for whoever runs these next

The suite needs a local PostgreSQL database and refuses to touch Neon —
`tests/conftest.py` exits unless the host is `localhost`. Setup is in the
README under "Running the Tests". On macOS:

```bash
brew install postgresql@16 && brew services start postgresql@16
createdb moneysmart_test
psql -d moneysmart_test -f docs/database/schema.sql
psql -d moneysmart_test -f docs/database/seed-data.sql
export TEST_DATABASE_URL="postgresql://$(whoami)@localhost:5432/moneysmart_test"
cd backend && pytest
```
