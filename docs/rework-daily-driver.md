# The rework (pull request #157): what changed and how to show it

The goal of the rework: MoneySmart should feel like a budgeting app someone
would open every day, not a set of forms on top of a database. It keeps the
same stack, the same look (colours, fonts, cards, dark mode) and almost all of
the backend. What changed is mostly what the user sees and whether the numbers
can be trusted.

The MS numbers (MS-110 to MS-136) are the review items it delivered; the review
itself is in git history (`docs/improvement-issues.md`, commit `0ba69b5`).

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

If asked "how do you know the numbers are right?": the backend tests include tests that the dashboard, reports and transaction totals always
agree, and that saving never counts as spending.

---

## Still open after the rework

- **MS-127**: a limit on sign-ups, shared rule checks in the backend.
- **MS-128**: move the remaining inline styles into CSS.
- **MS-131**: custom categories (five common names were added to the fixed list instead).
- **MS-135**: forgot password.

The frontend added one library, **Recharts** (the charts), so run `npm ci` in
`frontend/` after pulling.
