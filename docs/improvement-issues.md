# MoneySmart: improvement issues (MS-110 to MS-136)

A review of the app as a real budgeting tool: what is wrong, what is confusing
or overdone, and what is missing. Each item below is written in our usual
issue format.

**Status (2026-11-19):** pull request #157 (`rework/daily-driver`) delivers
most of this list. One tracking issue on GitHub lists, item by item, what the
pull request does and what is left; the items are not filed one by one. Still
open after #157: MS-127 (registration throttle, shared rule checks), MS-128
(moving inline styles into CSS), MS-131 (custom categories; five common
names were added instead), MS-135 (forgot password).

Everything marked **Checked** was reproduced on a local copy (local Postgres,
demo data), not guessed from reading the code.

## How to use this file

- Work top to bottom. P1 first, then P2, then P3. `optional` items are the first
  to cut.
- Size: **S** = about half a day, **M** = 1 to 2 days, **L** = 3 days or more.
- One pull request per issue, title starting with the MS number, as always.
- Code freeze is Dec 3 (the v1.0 milestone), so P1 and P2 should land by Nov 29.
- Numbers start at MS-110 because MS-109 is the last one used on GitHub.

## Summary

| ID | Title | Priority | Size | Where | Kind |
|---|---|---|---|---|---|
| MS-110 | Saving money is counted as spending | P1 | M | Both | Bug fix |
| MS-111 | Dashboard: period buttons break the charts and only change half the page | P1 | S | Frontend | Bug fix |
| MS-112 | Dashboard: "Left to spend" ignores income and unbudgeted spending | P1 | M | Both | Bug fix |
| MS-113 | Transactions: totals only add up the rows loaded so far | P1 | S | Both | Bug fix |
| MS-114 | Goals: "Add money" button on each goal card | P2 | M | Frontend | New feature |
| MS-115 | Goals: status follows the money (auto-achieved, no "achieved" at 9%) | P2 | S | Both | Bug fix |
| MS-116 | Only a Savings transaction can be linked to a goal | P2 | S | Backend | Bug fix |
| MS-117 | Bills: remember payments, undo a payment, catch up when months behind | P2 | M | Both | Bug fix |
| MS-118 | Import: two real identical purchases are refused as duplicates | P2 | S | Both | Bug fix |
| MS-119 | Dashboard: load totals from the Reports API, not every transaction | P2 | M | Frontend | Bug fix |
| MS-120 | Dashboard: upcoming bills, worst budgets first, shorter page | P2 | M | Frontend | New feature |
| MS-121 | Add forms: open with a button instead of filling the first screen | P2 | S | Frontend | Bug fix |
| MS-122 | Reports: charts, quick date ranges, loads on open | P2 | M | Frontend | New feature |
| MS-123 | Hide developer and demo leftovers from normal users | P2 | S | Frontend | Bug fix |
| MS-124 | Staying signed in: no surprise sign-out after 60 minutes | P2 | S | Both | Bug fix |
| MS-125 | Transactions: one list view, date shortcuts, fixed payment methods | P3 | S | Frontend | Bug fix |
| MS-126 | Budgets: month picker, see the expenses behind a budget | P3 | M | Frontend | New feature |
| MS-127 | Small backend fixes found in review | P3 | S | Backend | Bug fix |
| MS-128 | Frontend clean-up: shared helpers, plain wording, page titles | P3 | S | Frontend | Bug fix |
| MS-129 | Undo an import | optional | M | Both | New feature |
| MS-130 | Import a bank's own CSV (Date, Description, Amount) | optional | L | Both | New feature |
| MS-131 | Custom categories | optional | L | Both | New feature |
| MS-132 | Phone layout: bottom menu, transactions as rows not a wide table, bigger buttons | P2 | M | Frontend | Bug fix |
| MS-133 | First-run setup: a new account is guided, not shown a page of zeros | P3 | S | Frontend | New feature |
| MS-134 | Privacy page: what we store and how to delete it | P3 | S | Frontend | Writing |
| MS-135 | Forgot password | optional | L | Both | New feature |
| MS-136 | Works with a bad connection (service worker) | optional | M | Frontend | New feature |

Already open and still needed, not repeated here: MS-047 put the app online,
MS-092 change password, MS-093 delete account, MS-102 alerts bell, MS-107
browser notifications.

## What this list gets us, and what it does not

**After P1 and P2:** a web budgeting app whose numbers can be trusted and whose
main jobs (record, budget, bills, goals, reports) each take one or two clicks,
on a laptop and on a phone. That is a strong final-year project and something
a person could really use for manual budgeting.

**It is still not an app-store product.** Say this plainly if asked:

- It is a website that can be added to a phone's home screen (MS-106), not a
  native app. Listing it in the App Store or Google Play needs a wrapper
  (for example Capacitor), developer accounts, store review, a privacy policy
  and in-app account deletion (MS-093, MS-134). None of that is in scope.
- There is no bank connection. Every transaction is typed or imported from a
  file. Most people who stay with a budgeting app do so because it fills
  itself in. This is the biggest gap and it is out of reach for this term
  (it needs a paid service such as Plaid and a security review).
- There is no forgotten-password flow and no email check on sign-up (MS-135).
  A real user who forgets their password loses their account.
- It is not online yet (MS-047), the free hosting sleeps, the login throttle
  is per server, and there are no database backups.
- No accounts or balances (chequing, credit card), no split transactions, no
  money carried over between months, one currency (CAD), single user.

These are fair "future work" points for the presentation.

---

## MS-110: Saving money is counted as spending

**Labels:** `bug`, `area: Dashboard`, `where: Both`, `kind: Bug fix`, `P1` · **Size:** M

**Story:** when I move $900 into my savings goal, the app should say I saved
$900, not warn me that I am overspending.

**What is wrong (Checked).** A goal contribution is stored as an EXPENSE. Some
screens treat it as spending and some do not, so the numbers disagree:

| Place | Counts goal contributions as spending? |
|---|---|
| Dashboard income / spending / net | Yes |
| Dashboard "Savings rate" | Yes, so saving **more** makes the rate go **down** |
| `GET /alerts` OVERSPENDING | Yes |
| `GET /reports` | Yes |
| `GET /spending-summary` | Yes |
| `GET /spending-summary/estimate` | No |
| Budgets | No (Savings has no budget) |

Reproduced: income $1,000, groceries $300, $900 put toward a goal. The alert
said "You are spending more than you earn ... spent $1,200.00 and earned
$1,000.00". The user spent $300 and saved $900.

**Decisions already made**
- One rule everywhere: **spending = EXPENSE rows with no `savings_goal_id`**.
  **Saved = EXPENSE rows with a `savings_goal_id`.** Same rule the estimate
  already uses.
- Reports and the dashboard show three numbers: Income, Spending, Saved.
  Net = income - spending - saved (money left over), unchanged in value.
- Savings rate = saved / income, shown as 0% when income is 0.
- The OVERSPENDING alert compares spending (without saved) to income.
- Put the rule in one SQL fragment in one file and import it, like
  `BUDGET_WITH_PROGRESS`, so it cannot drift again.

**Finished when**
- [ ] Tests: the example above gives spending $300, saved $900, no
      OVERSPENDING alert, savings rate 90%.
- [ ] Dashboard, Reports, summary and alerts show the same spending figure for
      the same month (extend `test_consistency.py`).
- [ ] `docs/api-examples.md` updated for the new `saved` field.

---

## MS-111: Dashboard: period buttons break the charts and only change half the page

**Labels:** `bug`, `area: Dashboard`, `where: Frontend`, `kind: Bug fix`, `P1` · **Size:** S

**Story:** when I press "Last month" I expect the whole dashboard to show last
month, or the button to say clearly what it changes.

**What is wrong (Checked with the Alex demo account).**
- "Monthly spending trend, past 6 months" shows **one bar**. The chart is given
  the already filtered list, so on "This month" it only ever sees this month.
- On "Last month", "Spending by category" says **"No spending this month"**,
  because it filters last month's rows for the current month.
- "Left to spend this month", the tips, budgets and goals never change with the
  buttons, with nothing on screen to say so.

**Decisions already made**
- The trend chart always gets the unfiltered data and always shows 6 months.
- The category chart follows the selected period and its heading says which.
- The period buttons sit inside the cash-flow card they control, so it is clear
  they do not change the budget card.

**Finished when**
- [ ] Trend shows up to 6 bars on every period.
- [ ] Category chart shows last month's categories on "Last month".
- [ ] vitest tests for both, in `dashboardMetrics.test.js` or next to it.

---

## MS-112: Dashboard: "Left to spend" ignores income and unbudgeted spending

**Labels:** `bug`, `area: Dashboard`, `where: Both`, `kind: Bug fix`, `P1` · **Size:** M

**Story:** the big number on the dashboard should be the one I can trust before
I buy something.

**What is wrong (Checked).** "Left to spend this month" is the sum of what is
left in my budgets. Alex shows $315 left, with $3,200 income and $1,830 spent.
Rent ($1,200) has no budget, so it is ignored. With no budgets at all the same
label silently switches to income minus spending, a different meaning. Negative
values are hidden as $0 and the ring stops at 100%.

**Decisions already made**
- Rename the card **"Left in your budgets"** and show under it
  "Spent outside budgets: $X" (expenses this month in categories with no
  budget), so nothing is hidden.
- With no budgets, show "Left this month" = income - spending - saved, and a
  link "Set a budget".
- When over, show the amount in red as "$X over", never $0.
- Do the sum in the backend: add `unbudgeted_spent` to a small
  `GET /budgets/summary?month=` reply (limit, spent, remaining,
  unbudgeted_spent), so the Budgets page and the dashboard use one number.

**Finished when**
- [ ] Tests for the summary route: with budgets, without, over the limit, two
      users.
- [ ] Alex's dashboard shows $315 left in budgets and the unbudgeted amount.

---

## MS-113: Transactions: totals only add up the rows loaded so far

**Labels:** `bug`, `area: Transactions`, `where: Both`, `kind: Bug fix`, `P1` · **Size:** S

**Story:** "Total income", "Total expenses" and "Net cash flow" above the list
should be true for my filter, not for the first 50 rows.

**What is wrong.** The strip adds up `transactions` in the browser, which holds
one page (50 rows) until "Load more" is pressed. With the 1,200-row sample file
imported, the totals are wrong and change each time more rows load. The only
hint is small grey text. The "By Category" view has the same problem.

**Decisions already made**
- New `GET /transactions/summary` taking the same filters as the list (reuse
  the filter-building part of `_find_transactions`). Replies
  `{count, income, expenses, net}` calculated in SQL.
- The strip shows those numbers; "Transactions shown" becomes "50 of 1,234".
- Declared before `/{transaction_id}`, like `/export`.

**Finished when**
- [ ] Tests: totals match the export for the same filters; search and category
      filters apply; two users; needs login.
- [ ] Totals do not change when "Load more" is pressed.

---

## MS-114: Goals: "Add money" button on each goal card

**Labels:** `area: Goals`, `where: Frontend`, `kind: New feature`, `P2` · **Size:** M

**Story:** on my Vacation goal I press "Add money", type $50, and the bar moves.

**What is wrong.** Today the only way to save toward a goal is to leave the
Goals page, open Transactions, add an Expense, choose the Savings category and
then pick the goal from a dropdown at the bottom of the form. Nobody finds
this. The goal card also does not show what was added or when.

**Decisions already made**
- "Add money" opens a small form on the card (amount, date, optional note),
  the same pattern as "Mark paid" on a bill card.
- It calls the existing `POST /transactions` with type EXPENSE, category
  Savings and the goal id. No backend change.
- The card lists the last 3 contributions (date and amount) using
  `GET /transactions?category=Savings` filtered by goal in the browser, or a
  new `savings_goal_id` filter on the list route if that is simpler.
- Hidden on ACHIEVED and CANCELLED goals.

**Finished when**
- [ ] Adding money updates the bar without leaving the page.
- [ ] The transaction appears on the Transactions page under Savings.

---

## MS-115: Goals: status follows the money

**Labels:** `bug`, `area: Goals`, `where: Both`, `kind: Bug fix`, `P2` · **Size:** S

**What is wrong (Checked).**
- A goal with $90 of $1,000 saved can be set to ACHIEVED from the dropdown.
- A goal that reaches 100% stays ACTIVE until the user finds the dropdown.
- A goal whose target date has passed just says "12d overdue" with no next step.
- Statuses are shown in capitals as raw database words.
- "Active goals" on the Goals page and dashboard counts paused and achieved
  goals too.

**Decisions already made**
- `PATCH /saving-goals/{id}` refuses ACHIEVED below 100% with a 400:
  "This goal is not fully saved yet".
- The card shows a "Mark as achieved" button when progress is 100% and the goal
  is ACTIVE. No automatic change: nothing in this app happens on a timer.
- The dropdown is replaced by buttons: Pause / Resume, Cancel. Labels are
  "Active", "Paused", "Achieved", "Cancelled".
- A past-date goal shows "Target date passed" with a "Change date" button.
- "Active goals" counts only ACTIVE.

**Finished when**
- [ ] Tests: ACHIEVED at 99.9% refused, at 100% accepted.
- [ ] Dashboard and Goals page agree on the active count.

---

## MS-116: Only a Savings transaction can be linked to a goal

**Labels:** `bug`, `area: Goals`, `where: Backend`, `kind: Bug fix`, `P2` · **Size:** S

**What is wrong (Checked).** A $90 **Dining** expense linked to a goal counted
against the Dining budget (90% used) **and** as $90 saved toward the goal. The
same money is spent and saved at once. A goal can also be over-filled: $900 into
a $500 goal shows remaining -$400.

**Decisions already made**
- In `_check_rules` (transactions) and the same function in bills: a
  `savings_goal_id` is only allowed when the category is Savings, and a Savings
  transaction with no goal is still allowed. 400 with a clear message.
- The form already picks Savings when a goal is chosen; make it force it.
- Over-filling stays allowed (people do save extra) but `remaining_amount`
  never goes below 0 in the API reply.
- Existing rows: a numbered change file sets category to Savings where a goal
  is linked.

**Needs first:** MS-110 (same rule about what counts as saved).

**Finished when**
- [ ] Tests for create, update, import and bill pay.
- [ ] Change file `004_...sql` added and mirrored in `schema.sql`.

---

## MS-117: Bills: remember payments, undo a payment, catch up when months behind

**Labels:** `bug`, `area: Bills`, `where: Both`, `kind: Bug fix`, `P2` · **Size:** M

**What is wrong (Checked).**
- A bill 3 months overdue, paid once, is **still overdue** (the date moves one
  month). The user must press "Mark paid" three times and gets three
  transactions dated today.
- Pressing "Mark paid" by mistake cannot be undone. Deleting the transaction
  leaves the bill on its new date.
- The payment is only linked to the bill by the note text "Bill: Phone", so a
  bill has no payment history.
- "Autopay" does nothing except show a badge, and the bill still goes overdue.
- An income bill (a salary) says "Mark paid" and "overdue".
- The Bills page has no total: how much is due this month.

**Decisions already made**
- Change file: `transactions.bill_id UUID REFERENCES bills(id) ON DELETE SET
  NULL`. `pay_bill` fills it in.
- `POST /bills/{id}/pay` with a late bill: the next due date moves forward
  until it is after `paid_on`'s period, in one step. One transaction.
- Deleting a transaction that has a `bill_id` and is that bill's latest payment
  moves `next_due_on` back one period. The card shows "Last paid Nov 3" with an
  "Undo" link for the most recent payment.
- Autopay: keep the label, add the hint "You still confirm it here". Do not
  build automatic payments.
- Income bills say "Mark received" and "Expected", not "paid" and "overdue".
- Stat strip gains "Due this month: $X".

**Finished when**
- [ ] Tests: catch-up for weekly, monthly, yearly; undo restores the date; two
      users; deleting the bill keeps its transactions.

---

## MS-118: Import: two real identical purchases are refused as duplicates

**Labels:** `bug`, `area: Import/Export`, `where: Both`, `kind: Bug fix`, `P2` · **Size:** S

**What is wrong (Checked).** Two $3.35 bus fares on the same day, in one file,
are a normal thing. The second is refused as "duplicate of row 2 in this file"
and there is no way to say "no, it is real".

**Decisions already made**
- Rows that match an **existing** transaction are still refused (this is what
  protects a file being uploaded twice).
- Rows that only match an **earlier row in the same file** are saved, and listed
  under `changed` as "same as row 2, saved anyway", so nothing is silent.
- The result panel gets a line explaining the difference.

**Finished when**
- [ ] Tests: same file twice saves nothing the second time; two equal rows in
      one file both save.
- [ ] `docs/api-examples.md` and the import sample notes updated.

---

## MS-119: Dashboard: load totals from the Reports API, not every transaction

**Labels:** `area: Dashboard`, `where: Frontend`, `kind: Bug fix`, `P2` · **Size:** M

**What is wrong.** The dashboard downloads **every** transaction the user has
(`listAllTransactions`, 200 at a time) and adds them up in the browser with
JavaScript numbers. With a 5,000-row import that is 25 requests on every visit,
and it duplicates sums the Reports API already does in SQL with exact decimals.

**Decisions already made**
- Income, spending, saved, category chart: `GET /reports` for the selected
  period.
- Trend chart: `GET /reports` for the last 6 months with `group_by=month`.
- Recent transactions: `GET /transactions?limit=5`.
- Delete `listAllTransactions` once nothing uses it.

**Needs first:** MS-110, MS-111.

**Finished when**
- [ ] Opening the dashboard makes a fixed number of requests (check in the
      developer tools panel) however many transactions exist.
- [ ] Dashboard numbers equal the Reports page for the same dates.

---

## MS-120: Dashboard: upcoming bills, worst budgets first, shorter page

**Labels:** `area: Dashboard`, `where: Frontend`, `kind: New feature`, `P2` · **Size:** M

**What is wrong (Checked).**
- Bills do not appear on the dashboard at all. An overdue bill is invisible
  until the Bills page is opened.
- "Budgets this month" shows the first 3 in alphabetical order. For Alex the
  tips say a budget is over its limit, and the over-limit one (Transport) is
  the one that is hidden.
- The page is eight panels long. "Spending summary" repeats the spending figure
  already in the top card. The tips card always adds the same filler sentence
  about goals, and "Review those categories before adding more spending" is
  advice, which we said the app does not give.
- A goal at 100% still takes a slot in the goals widget.

**Decisions already made**
- New "Bills" widget: overdue and due-soon bills from `GET /bills`, soonest
  first, at most 4, with a link to the Bills page.
- Budgets widget sorted by `spent_percent` descending.
- Goals widget shows ACTIVE goals only, nearest target date first.
- Summary sentence moves into the top card as one line; its panel is removed.
- Tips: remove the always-on goals sentence; reword the rest as facts
  ("Transport is over its limit by $15"). Hide the card when there is nothing
  specific to say.

**Finished when**
- [ ] Alex's dashboard shows the overdue bill and Transport first.
- [ ] No sentence on the dashboard tells the user what to do.

---

## MS-121: Add forms: open with a button instead of filling the first screen

**Labels:** `area: App frame`, `where: Frontend`, `kind: Bug fix`, `P2` · **Size:** S

**What is wrong (Checked).** Transactions, Budgets, Bills and Goals all start
with a full add form. On a laptop the form fills the screen and the thing the
page is for (an overdue bill, an over-limit budget) is below the fold. On a
phone it is two screens down.

**Decisions already made**
- Each page shows its summary and list first, with one primary button in the
  page header: "Add transaction", "Add budget", "Add bill", "Add goal".
- The button opens the existing form in the same panel, above the list. The
  form closes after a successful save, except Transactions, which stays open
  for entering several in a row.
- When the list is empty the form starts open.
- Remove the "Refresh" buttons: every change already reloads the list.

**Finished when**
- [ ] On all four pages the first screen at 1280x800 shows the summary and the
      first rows.
- [ ] Dashboard "Add transaction" link opens the page with the form open.

---

## MS-122: Reports: charts, quick date ranges, loads on open

**Labels:** `area: Reports`, `where: Frontend`, `kind: New feature`, `P2` · **Size:** M

**What is wrong.** The Reports page is empty until "View report" is pressed,
then shows two tables of numbers. There is no chart on the page called Reports.
Income categories and spending categories are mixed in one table, so Salary
has a Spending column of $0.00 and Rent has an Income column of $0.00.

**Decisions already made**
- Loads this month on open.
- Buttons: This month, Last month, Last 3 months, This year, Custom.
- Spending by category as horizontal bars with the share in percent (reuse the
  dashboard's `chart-row` styles; no chart library).
- Trend as bars, income and spending side by side per period.
- Two tables: Spending by category, Income by category.
- Clicking a category opens Transactions filtered to it and the date range.

**Needs first:** MS-110 (Saved column).

**Finished when**
- [ ] Report appears without pressing anything.
- [ ] CSV download still matches the tables.

---

## MS-123: Hide developer and demo leftovers from normal users

**Labels:** `area: App frame`, `where: Frontend`, `kind: Bug fix`, `P2` · **Size:** S

**What is wrong (Checked).**
- The login page shows "Quick fill demo accounts: Alex (Demo), Priya (Demo)" to
  everyone.
- The sidebar has "Show developer tools" (request log and server status).
- Settings shows the raw "Account ID" UUID, and a "Workspace Defaults" panel of
  three settings that cannot be changed (Currency, Budget Cycle) with theme
  names "Kanso Sumi Night" / "Kanso Warm Porcelain".
- The sign-out button says "Exit".
- Small labels above headings use internal words: "Workspace", "Guards",
  "Ledger", "Spending Guardrails", "New Milestone".

**Decisions already made**
- Demo buttons and developer tools only render when `import.meta.env.DEV` is
  true, or when the build sets `VITE_DEMO=1` (so the demo build can keep them).
- Remove Account ID and the Workspace Defaults panel. Theme becomes one row:
  "Theme: Light / Dark".
- "Exit" becomes "Sign out".
- Replace the labels with plain ones or remove them.

**Finished when**
- [ ] `npm run build` output has no demo emails on the login page unless
      `VITE_DEMO=1`.

---

## MS-124: Staying signed in: no surprise sign-out after 60 minutes

**Labels:** `area: Login`, `where: Both`, `kind: Bug fix`, `P2` · **Size:** S

**What is wrong.** The login token lasts 60 minutes and is never renewed. A
user who is half way through typing transactions is sent to the login page and
loses the form. It will also happen in the middle of a demo that starts more
than an hour after signing in.

**Decisions already made**
- Keep it simple, no refresh tokens: `POST /auth/refresh` takes a still valid
  token and returns a new one. The frontend calls it when the token has less
  than 15 minutes left and the user makes a request.
- A token that has already expired still needs a full sign-in.
- Document in `security.py` that sign-out still cannot cancel a token (known
  limit from the week 9 review).

**Finished when**
- [ ] Tests: refresh with a valid token, an expired one, none.
- [ ] With `JWT_EXPIRE_MINUTES=2` locally, using the app for 5 minutes does not
      sign the user out.

---

## MS-125: Transactions: one list view, date shortcuts, fixed payment methods

**Labels:** `area: Transactions`, `where: Frontend`, `kind: Bug fix`, `P3` · **Size:** S

**What is wrong.**
- Three view modes (List, By Category, Cards). Cards shows the same data as the
  list using more space, in a second 148-line component that repeats the row's
  edit and delete logic. By
  Category only groups the rows loaded so far and cannot edit, and Reports
  already does this job properly.
- Date filters are two date pickers only.
- Payment method is free text, so "Debit", "debit" and "DEBIT CARD" are three
  different values.

**Decisions already made**
- Keep List. Remove Cards and By Category (and `TransactionCard.jsx`,
  `transactionGroups.js` and its test).
- Add shortcuts next to From / To: This month, Last month, Last 30 days.
- Payment method becomes a dropdown: Cash, Debit, Credit, Transfer, Other.
  Imported values that do not match are kept as typed.

**Finished when**
- [ ] One view, shortcuts fill both dates, lint and tests pass.

---

## MS-126: Budgets: month picker, see the expenses behind a budget

**Labels:** `area: Budgets`, `where: Frontend`, `kind: New feature`, `P3` · **Size:** M

**What is wrong.** The Budgets page lists every month ever budgeted, one under
another, so it grows forever. A budget card says "$170 spent" with no way to
see which expenses those were. "Copy from last month" only appears when the
month is completely empty. The API accepts a budget for January 2056.

**Decisions already made**
- Month picker at the top (previous / next arrows, default this month); the
  page shows that month only.
- "View expenses" on a card opens Transactions filtered by category and month.
- "Copy from last month" is offered whenever last month has a category this
  month lacks (the API already skips existing ones).
- Backend refuses a budget month more than 12 months ahead or behind, matching
  what the form offers.

**Finished when**
- [ ] Tests for the 12-month rule.
- [ ] Past months reachable with the arrows.

---

## MS-127: Small backend fixes found in review

**Labels:** `where: Backend`, `kind: Bug fix`, `P3` · **Size:** S

The first three were **Checked** on a local copy; the rest were found by
reading the code.

- [ ] A saving goal named only spaces (`"   "`) is accepted. Trim and refuse,
      as bills already do (`_tidy_name`).
- [ ] A duplicate goal name answers 400 "Could not create saving goal". Answer
      409 "You already have a goal with this name", as bills and budgets do.
- [ ] `PATCH /saving-goals/{id}` returns the goal without `saved_amount` and
      `progress_percent`, unlike GET. Read it back through the progress view.
- [ ] `saving_goals.py` validates `status` by hand with a set. Use
      `Literal[...]` like `TransactionType`.
- [ ] `GET /spending-summary` uses the database's `CURRENT_DATE` while bills,
      alerts and warnings accept the browser's `today`. Accept `today` here and
      in `/estimate` too, so "this month" means the same thing on every card.
- [ ] `spending_summary` calculates `percent_change` and nothing shows it.
      Remove it or use it.
- [ ] Registration has no throttle (open since the week 9 review). Reuse
      `rate_limit.py`, keyed by caller.
- [ ] `_check_rules`, `_integrity_error` and the goal-ownership query are
      copied between `transactions.py` and `bills.py`. Move the shared part to
      one function.

**Finished when**
- [ ] One test per bullet.

---

## MS-128: Frontend clean-up: shared helpers, plain wording, page titles

**Labels:** `where: Frontend`, `kind: Bug fix`, `P3` · **Size:** S

- [ ] `getToneForCategory` and `getMonogram` are copied into four files, and
      `getInitials` into two. Move them to one file.
- [ ] The dashboard has no `PageHeader`, so the browser tab keeps the previous
      page's title (it says "Sign in · MoneySmart" after signing in). Checked.
- [ ] Category icons are two letters ("DI", "GR"). Give each fixed category its
      own colour in `categories.js` and use it in the charts, the budget ring
      and the lists, so Dining is the same colour everywhere.
- [ ] Deleting uses the browser's `window.confirm`. Use one small in-page
      confirm component so it matches the app and works in the installed
      phone app.
- [ ] Inline `style={{...}}` blocks all over `DashboardPage.jsx` and the cards.
      Move them into classes in `App.css`.
- [ ] The nav says "Overview", the address says `/dashboard` and the code says
      Dashboard. Pick "Dashboard".

**Finished when**
- [ ] Lint, vitest and build pass; no visual change except the items above.

---

## MS-129: Undo an import

**Labels:** `area: Import/Export`, `where: Both`, `kind: New feature`, `optional` · **Size:** M

**Story:** I imported the wrong file with 1,200 rows. I want one button to take
it back, not 1,200 delete clicks.

**Decisions already made**
- Change file: `transactions.import_batch UUID NULL`. One import = one id,
  returned in the import reply.
- `DELETE /transactions/import/{batch}` removes that user's rows from that
  batch. The result panel shows "Undo this import" until the page is left.

**Finished when**
- [ ] Tests: undo removes only that batch; another user's batch id answers 404.

---

## MS-130: Import a bank's own CSV (Date, Description, Amount)

**Labels:** `area: Import/Export`, `where: Both`, `kind: New feature`, `optional` · **Size:** L

**What is wrong (Checked).** A file as a bank exports it (`Date, Description,
Amount`, with `11/03/2026` and `-4.50`) is refused: "Missing column(s): type,
category". Today the import only reads a file shaped like our own export, so a
real user has to rebuild their statement by hand first.

**Decisions already made**
- If `type` is missing, a negative amount is an EXPENSE and a positive one is
  INCOME.
- If `category` is missing, save as Other and list it under `changed`.
- `description` is accepted as another name for `note`.
- Dates also accepted as `MM/DD/YYYY` and `DD-Mon-YYYY`; an ambiguous date
  (`03/04/2026`) is read as month first and the panel says so.
- No column-mapping screen. That is too big for this term.

**Finished when**
- [ ] A new sample file `docs/import-samples/bank-style.csv` imports cleanly.

---

## MS-131: Custom categories

**Labels:** `area: Transactions`, `where: Both`, `kind: New feature`, `optional` · **Size:** L

**What is wrong.** Categories are a fixed list of 14. There is no Subscriptions,
Insurance, Education, Travel, Pets or Childcare, so real spending piles up in
"Other", and an imported "Coffee" becomes "Other" too. Other then cannot be
budgeted in any useful way.

**Decisions already made**
- Cheapest useful step first: add the missing common names to the fixed list
  (Subscriptions, Insurance, Education, Travel, Personal care). This is a
  one-line change in `categories.py` and `categories.js` and can be done alone
  as size S.
- Full custom categories (a `categories` table per user) only if time remains
  after code freeze planning. It touches every form, budgets, import and the
  category test, so do not start it after Nov 26.

**Finished when**
- [ ] New names selectable everywhere; `test_categories.py` still passes.

---

## MS-132: Phone layout: bottom menu, transactions as rows not a wide table, bigger buttons

**Labels:** `area: App frame`, `where: Frontend`, `kind: Bug fix`, `P2` · **Size:** M

**Story:** I record spending on my phone, standing at a till. It has to work
with one thumb.

**What is wrong (Checked at 375 x 812, a normal phone).**
- On Transactions the list starts **1,979 px** down the page, about two and a
  half screens, under the add form and the filters.
- The transaction table is 722 px wide inside a 319 px box, so every row has
  to be scrolled sideways to see the amount and the Edit button.
- 64 buttons, links and inputs on that page are under 32 px tall. The usual
  minimum for a finger is 44 px.
- Every page change needs the menu button at the top, then a second tap.
- The greeting takes two lines of very large text before any number shows.

**Decisions already made**
- Under 640 px: a fixed bottom bar with Dashboard, Transactions, Budgets,
  Bills, and "More" (Goals, Reports, Settings, Sign out). The top menu button
  goes away.
- Under 640 px each transaction is two lines (category and note on the left,
  amount on the right, date under) and tapping it opens Edit / Delete. No
  sideways scrolling. The table stays on wider screens.
- Filters fold into one "Filters" button on a phone.
- All buttons, selects and inputs at least 44 px tall on a phone.
- Number fields use `inputMode="decimal"` so the phone shows the number pad.

**Needs first:** MS-121 (forms behind a button), MS-125 (one list view).

**Finished when**
- [ ] At 375 px wide no page scrolls sideways and the first transaction is on
      the first screen.
- [ ] Adding an expense from the dashboard takes at most 4 taps plus typing.
- [ ] Screenshots of all seven pages at 375 px in the pull request.

---

## MS-133: First-run setup: a new account is guided, not shown a page of zeros

**Labels:** `area: Dashboard`, `where: Frontend`, `kind: New feature`, `P3` · **Size:** S

**What is wrong.** A new account lands on a dashboard of $0.00, 0%, "No
summary yet", "No estimate yet", "No spending this month" and three more empty
panels. Nothing says what to do first.

**Decisions already made**
- When the account has no transactions, the dashboard shows one "Get started"
  card instead of the charts, summary and estimate panels, with three steps
  that tick themselves off: add your income, add an expense or import a file,
  set your first budget. Each links to the right page with the form open.
- The card disappears once all three are done. Nothing is stored: it is worked
  out from the data already loaded.

**Finished when**
- [ ] A fresh account sees the card; Alex does not.

---

## MS-134: Privacy page: what we store and how to delete it

**Labels:** `area: Settings`, `where: Frontend`, `kind: Writing`, `P3` · **Size:** S

**What is wrong.** The app holds people's income and spending and says nothing
about what is kept, where, or how to remove it. Sign-up has no link to any
terms. This is expected of any finance app and is an easy question from a
professor.

**Decisions already made**
- One page `/privacy`, linked from sign-up and Settings, in plain words: what
  is stored (email, a scrambled password, what you type in), where (Neon,
  Render), that nothing is shared or sold, that there is no bank connection,
  how to export (CSV) and how to delete the account (MS-093).
- Labelled as a course project, not legal advice.

**Needs first:** MS-093.

**Finished when**
- [ ] Page reachable signed in and signed out.

---

## MS-135: Forgot password

**Labels:** `area: Login`, `where: Both`, `kind: New feature`, `optional` · **Size:** L

**What is wrong.** There is no way back into an account after a forgotten
password, and sign-up does not check that the email belongs to the person.

**Decisions already made**
- Only build this if the team is ready to add an email service (for example
  Resend's free tier) and a new table of one-time reset tokens (stored hashed,
  30-minute expiry, single use). It is the first feature that sends anything
  outside the app, so it needs its own testing.
- If it is cut: say so on the login page ("Forgot your password? Contact the
  team") and list it as future work. Do not fake it.

**Finished when**
- [ ] Tests: token works once, expires, and the reply is the same whether or
      not the email exists.

---

## MS-136: Works with a bad connection (service worker)

**Labels:** `area: App frame`, `where: Frontend`, `kind: New feature`, `optional` · **Size:** M

**What is wrong.** The app has a manifest and icons (MS-106) but no service
worker. Opened from the home screen with no signal it shows the browser's
error page, and on Android it may not be offered for install at all.

**Decisions already made**
- Cache the app's own files only (`vite-plugin-pwa`, default settings), so the
  app opens and shows "You are offline" with a retry.
- Do **not** cache API replies or queue changes for later. Showing old money
  figures as if they were current is worse than showing none.

**Finished when**
- [ ] With the network switched off in the browser, the installed app opens to
      the offline message.

---

## Looked at and fine, do not spend time here

- Money is stored and summed as exact decimals in the database; amounts are
  always positive with a type column.
- One user cannot reach another's rows (every query filters on the token's
  user id).
- Budgets as whole calendar months, one per category per month.
- Budget and goal progress calculated from transactions, never stored.
- CSV export defuses spreadsheet formulas; import is limited to 2 MB and
  5,000 rows.
- Alerts are worked out on request, so they cannot go stale.
