# The `rework/daily-driver` branch: what changed and how to show it

The goal of this branch: MoneySmart should feel like a budgeting app someone
would open every day, not a set of forms on top of a database. It keeps the
same stack, the same look (colours, fonts, cards, dark mode) and almost all of
the backend. What changed is mostly what the user sees and whether the numbers
can be trusted.

This list follows `docs/improvement-issues.md` (MS-110 to MS-136); the MS
number is given where one applies.

---

## What a user notices

### The numbers are right
- **Saving is no longer counted as spending** (MS-110). Moving $900 into a
  goal used to show as $900 of spending and could raise "You are spending more
  than you earn". Every screen now shows three separate figures: **Income,
  Spending, Saved**. The savings rate now goes *up* when you save more.
- **Totals cover everything, not one page** (MS-113). The figures above the
  transaction list are added up by the database for the whole filter.
- **"Left in your budgets" no longer hides rent** (MS-112). The dashboard also
  shows "Spent outside budgets", so spending in a category with no budget is
  visible.
- **A goal can only be marked achieved once it is fully saved** (MS-115), and
  money put toward a goal is always filed as Savings (MS-116).

### Everyday use is faster
- **One "+" button on every page** adds a transaction. On a phone it sits in
  the middle of a bottom bar, like a banking app (MS-132).
- **The form asks "Expense, Income or Saving?"** instead of making the user
  know that a saving is stored as an expense.
- **Goals have an "Add money" button** and a History list (MS-114).
- **Bills remember payments** (MS-117). One "Mark paid" catches up a bill that
  is months late; "Undo" puts it back exactly as it was.
- **A bank's own CSV file imports as it is** (date, description, signed
  amount), and a whole import can be undone in one step (MS-129, MS-130).

### It tells you what needs attention
- **Alerts bell** with a count: budgets near or over, bills due or overdue,
  goals behind (MS-102). Each alert links to its page and can be dismissed.
- **Browser notifications**, off until switched on in Settings (MS-107).
- **"Worth knowing"** on the dashboard: up to three facts with their numbers,
  never advice (MS-109).

### It looks finished
- New **dashboard**: the month at a glance, budgets fullest first, upcoming
  bills, a 6-month chart, and where the money went.
- **Reports** with real charts (bars over time, rings by category) and
  one-press date ranges (MS-122). Clicking a category opens its transactions.
- **Phone layout**: bottom bar, no sideways scrolling, filters folded behind a
  button, forms open as sheets from the bottom.
- **A new account** sees three "Get started" steps instead of a page of $0.00
  (MS-133).
- **Settings**: change password (MS-092), delete account (MS-093), theme,
  notifications, and a plain-language privacy page (MS-134).
- Developer tools and demo-account buttons only appear in the development
  build, never to a real user (MS-123).

---

## A 3-minute demo route through the new parts

Sign in as `alex.demo@example.com` (reset the demo data first, see
`docs/demo-runbook.md`).

1. **Dashboard.** Point at Income / Spending / Saved, the budget ring, "Spent
   outside budgets", and the bills that are due. "Worth knowing" says
   Transport is over budget.
2. Press **+**, choose **Saving**, put $50 toward Emergency Fund. The card
   updates without reloading: Saved goes up, Spending does not.
3. **Bell.** Show the alerts, press **Open** on the overdue Netflix bill.
4. **Bills.** Mark Netflix paid; it moves to next month and shows "Last paid".
   Press **Undo**: it is overdue again, and the transaction is gone.
5. **Transactions.** Import `docs/import-samples/demo-good.csv`, then press
   **Undo this import**.
6. **Reports.** Press **Last 3 months**, click **Dining** in the ring: it opens
   exactly those transactions.
7. Shrink the browser (or open it on a phone) to show the bottom bar.

If asked "how do you know the numbers are right?": the backend has 629 tests,
including tests that the dashboard, reports and transaction totals always
agree, and that saving never counts as spending.

---

## Before this can run online

- **Apply database change 004 to Neon before merging.** Since MS-047, every
  merge to `main` goes live on Render within minutes, and this branch's code
  reads columns that only change 004
  (`docs/database/changes/004_transaction_links.sql`) creates. Merged first,
  the live app would fail on bills, deleting a transaction and import until
  004 is applied. Run `python scripts/apply_db_changes.py --apply` (Neon has
  001 to 003 as of 2026-11-19), then merge.
- Change 004 is safe for the code already live: it only adds columns, indexes
  and one rule, and a read-only count on 2026-11-19 found **0 of 88** live
  transactions that its one `UPDATE` would touch. Nothing is deleted.
- `npm ci` in `frontend/`: one new library, **Recharts**, for the charts.

## Checked on this branch

- Backend: 629 tests pass. Frontend: 39 tests, lint and build pass.
- Every page screenshotted at laptop and phone size, light and dark: no
  console errors, nothing scrolls sideways.
- Clicked through in a real browser: sign in, add / edit / delete a
  transaction, add / edit / delete a budget, add money to a goal, add a bill,
  pay it and undo, delete through the "⋯" menu, wrong password in Settings,
  the alerts bell, and reports to filtered transactions.
