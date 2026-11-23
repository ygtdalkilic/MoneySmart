# The test checklist, as something you can run (MS-058)

`docs/test-checklist.md` says what every page and feature should do. These
three scripts check those lines against a real browser and a real backend,
and print PASS or FAIL for each one.

They are separate from `backend/tests`. Those tests call the API in the same
process. These drive the app the way a person does, so they catch the things
unit tests cannot: a page that renders nothing, a filter that does not reach
the list, a button that is disabled when it should not be.

## Run them

Start the app first, with the demo data freshly reset:

```bash
cd backend
export DEMO_DATABASE_URL="postgresql://$(whoami)@localhost:5432/moneysmart_demo"
python scripts/reset_demo.py
DATABASE_URL="$DEMO_DATABASE_URL" JWT_SECRET="any-32-character-string-for-local-use" \
  python -m uvicorn app.main:app --port 8000

# a second terminal
cd frontend && npm run dev
```

Then:

```bash
cd qa
npm install          # the first time only, about 150 MB for the browser
npx playwright install chromium
npm run all
```

**Reset the demo data before each run.** The checklist adds a transaction, so
a second run without a reset moves the Dining budget from "near its limit"
to "over", and the alert checks then read differently.

| Script | What it covers |
|---|---|
| `checklist.mjs` | The checklist in `docs/test-checklist.md`: sign-in, every page, the money flow, budgets, bills, goals, reports, settings, privacy |
| `verify-done.mjs` | The acceptance wording of the week 10 and 11 tasks that are marked Complete |
| `edges.mjs` | A brand-new empty account, phone width, the menu, the alerts screen, and whether the totals match the rows behind them |

Each script exits non-zero if any line fails, so they work in CI as well.

## If a line fails

Check the app first, then the script. The run on 2026-11-23 had eight lines
fail at first, and every one of them was the script holding an old idea of
the interface, not a fault in the app. `docs/test-results-week12.md` lists
them. Change a check only after you have looked at the screen yourself.
