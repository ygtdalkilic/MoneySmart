# Demo runbook (MS-048, MS-050)

Everything needed to put MoneySmart in front of someone: the accounts to sign
in with, how to reset their data beforehand, and the click-through to confirm
the app works before you rely on it.

---

## Demo accounts

Both are seeded by the reset script below, and both use the password
`Password123!`.

| Account | Email | What it shows |
|---------|-------|---------------|
| Alex | `alex.demo@example.com` | The full demo: three months of history, four budgets, four saving goals |
| Priya | `priya.demo@example.com` | A second account, to show one user never sees another's data |

> Demo data only. `Password123!` is written down here on purpose and must never
> be reused for anything real.

After a reset, Alex's screens show:

| Category | Spent / limit | Status |
|----------|---------------|--------|
| Transport | $165 / $150 | **EXCEEDED** — the top of the warnings list |
| Dining | $170 / $200 (85%) | **WARNING** — past its 80% threshold |
| Groceries | $200 / $400 | OK |
| Entertainment | $0 / $100 | OK, and absent from the warnings list |

plus a spending summary comparing this month with last, a next-month estimate
built from the three previous months (including a Dining spike), and one saving
goal in each of the four states (ACTIVE, ACHIEVED, PAUSED, CANCELLED).

---

## Resetting the demo data

```bash
cd backend
export DEMO_DATABASE_URL="postgresql://...dev-branch.../neondb?sslmode=require"
python scripts/reset_demo.py
```

It prints what the demo will show, so a bad reset is obvious here rather than
on screen in front of an audience:

```text
  Alex's budgets this month:
    Transport      $  165.00 / $150.00     110.0%  EXCEEDED
    Dining         $  170.00 / $200.00      85.0%  WARNING
    Groceries      $  200.00 / $400.00      50.0%  OK
    Entertainment  $       0 / $100.00       0.0%  OK
```

### Where `DEMO_DATABASE_URL` comes from

The **Dev** branch in Neon, not `production`. Neon Console → project
**Moneysmart** → **Branches** → **Dev** → **Connect**, then copy the connection
string the same way as in README section 4.

### Why the dates are generated rather than fixed

`docs/database/seed-data.sql` uses fixed dates in July–September 2026. Loading
it before a demo in any later month leaves the dashboard empty, the spending
summary unavailable and the warnings list blank, because all three ask about
*this* month. The script builds the same situations around whatever today is,
so the demo looks the same whenever it runs.

### What protects production

Two guards, plus the way the statements are written:

1. It reads **`DEMO_DATABASE_URL`**, never `DATABASE_URL`. Resetting the shared
   branch would take a deliberate act, not a forgotten variable.
2. It refuses to run when `DEMO_DATABASE_URL` matches the `DATABASE_URL` in
   `backend/.env`, read from the file rather than the environment so an
   exported variable cannot defeat the check.
3. Every statement is scoped to the two demo user ids, and no table is ever
   dropped. A reset pointed at the wrong database can still only affect the
   demo accounts.

Both refusals are worth seeing once:

```text
Refusing to run: DEMO_DATABASE_URL is the same database as DATABASE_URL in backend/.env.
```

---

## The click-through (MS-050)

### Automatic

Walks the whole journey against any address and prints PASS or FAIL per step.
One failure does not stop the rest, so a single run lists every problem.

```bash
cd backend
python scripts/click_through.py                                # local backend
python scripts/click_through.py https://moneysmart-api.onrender.com
```

It covers: the API answers → the database is reachable → sign up → the token
identifies the user → the display name can be changed → a request without a
token is refused → a CSV imports →
the rows are listed → add, edit and delete a transaction → export a CSV → set a
budget → spend past its threshold → it appears in the warnings list → create a
saving goal → contribute to it → the spending summary answers → the estimate
answers → a second account sees none of it.

It exits non-zero when any step fails, so it also works as a smoke test after a
deploy. It signs up a throwaway account (`clickthrough-<random>@example.com`)
and leaves it behind; there is no delete-account endpoint yet, which is why it
belongs against the Dev branch or a local backend rather than production,
unless you are deliberately checking the live site before a demo.

### By hand, in the browser

The script exercises the API. These steps check the parts only a person can
see. Tick each one before a demo.

| # | Step | What to look for |
|---|------|------------------|
| 1 | Open the app signed out | You land on **/login**, not on a blank dashboard |
| 2 | Open `/budgets` directly while signed out | Still the login page, and after signing in you arrive at `/budgets`, not the dashboard |
| 3 | Sign up a new account | You end up signed in on the dashboard |
| 4 | Dashboard with no data | Every panel says what is missing ("No transactions yet.") — no spinner that never ends, no red error |
| 5 | Transactions → Import, pick `docs/import-samples/demo-good.csv` | "8 saved, 0 refused" |
| 6 | Import `docs/import-samples/demo-with-mistakes.csv` | The bad rows are listed with reasons; the good ones still save |
| 7 | Add a transaction by hand | It appears at the top of the list |
| 8 | Budgets → add a budget for a category you have spent in | The card shows the right percentage and badge |
| 9 | Spend past 80% of it | The card badge turns **Near limit** and the **Budget warnings** panel lists it |
| 10 | Spend past 100% | The badge turns **Limit reached** and that budget moves to the top of the warnings panel |
| 11 | Budgets with nothing near its limit | The warnings panel says "No budget warnings." |
| 12 | Saving goals → add one, then a transaction linked to it | Progress moves |
| 13 | Dashboard → spending summary | A sentence with real amounts, or a plain "No summary yet" |
| 13b | Settings → change your display name, Save | The sidebar and the dashboard greeting both update straight away; clearing it falls back to your email |
| 14 | Sign out | You land on the login page and cannot go back with the browser's Back button |
| 15 | Sign in as Priya and look at every screen | None of Alex's data is visible anywhere |
| 16 | Reload while on `/budgets` | The page comes back, not a "Not Found" |

### If a step fails

Open an issue with the step number, the address it ran against and what
appeared instead. That is what MS-051 ("fix anything that stops the demo") then
works through.

---

## Before a demo, in order

1. `python scripts/reset_demo.py` against the Dev branch, and read the table it
   prints.
2. Open the backend's `/health/db` a minute early — the free Render tier sleeps
   after 15 minutes and takes about a minute to wake.
3. `python scripts/click_through.py <backend address>` — expect every step to
   pass.
4. Sign in as Alex and glance at the dashboard, so the first screen of the demo
   is already warm.
