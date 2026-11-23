# Test checklist (MS-058)

Every page and every feature, with what should happen. Use it before a demo,
before a release, and after any change that touches more than one screen.

Most lines are checked automatically by the scripts in [`qa/`](../qa/), which
print PASS or FAIL for each one. The lines marked **by hand** need a person,
because they are about how something looks or feels.

**Before you start:** reset the demo data, then start the backend and the
frontend. The steps are in [`qa/README.md`](../qa/README.md). The checklist
adds a transaction, so a second run without a reset reads differently.

Accounts: `alex.demo@example.com` (the full demo) and
`priya.demo@example.com` (the second user). Both use `Password123!`.

---

## 1. Getting in, and staying out

| # | Do this | What should happen |
|---|---|---|
| A1 | Sign out, then ask for `/budgets` | The login page opens. No budget data appears first. |
| A2 | Sign in from there | You arrive at `/budgets`, the page you asked for, not the dashboard. |
| A3 | Sign in with the wrong password | "Incorrect email or password". The message does not say whether the email exists. |
| A4 | Get the password wrong five times | The sixth try says to wait, in plain words, and gives a `Retry-After`. |
| A5 | Open `/nothing-here` | A "page not found" page, not a blank screen. |
| A6 | Sign in, close the tab, open the app again | Still signed in. |
| A7 **by hand** | Leave the app open for over an hour, then click something | It returns to the login page and says the session ended. |

## 2. Every page

For each of Dashboard, Transactions, Budgets, Bills, Saving goals, Reports
and Settings:

| # | Do this | What should happen |
|---|---|---|
| B1 | Open the page | It shows its content within a second or two. No red error box. |
| B2 | Look at the menu | The page you are on is marked. |
| B3 | Reload the page | The same page comes back, not "not found". |
| B4 | Open it on a brand-new account | It explains that there is nothing yet. No `NaN`, no `undefined`, no blank panel. |

## 3. Money in and out

| # | Do this | What should happen |
|---|---|---|
| C1 | Transactions, then Add transaction | The form opens at the top of the page. |
| C2 | Add an expense of $13.57 for Dining | It appears in the list straight away, and the totals above change. |
| C3 | Filter by category Dining | Only Dining rows remain, and the Category control shows Dining. |
| C4 | Reload while filtered | The filter is still applied, and still shown in the control. |
| C5 | Search for a word in a note | Only rows with that word remain. |
| C6 | Edit a transaction's amount | The list and the totals both follow. |
| C7 | Delete a transaction | It goes, and any budget it counted against gets the money back. |
| C8 | Export CSV | A file downloads with a sensible name. |
| C9 | Import `docs/import-samples/demo-good.csv` | 8 saved, 0 refused. |
| C10 | Import `docs/import-samples/demo-with-mistakes.csv` | The good rows save. Every refused row is listed with a reason. |
| C11 | Try an expense dated tomorrow | Refused, with a reason. |

## 4. Budgets

| # | Do this | What should happen |
|---|---|---|
| D1 | Budgets, then Add budget | The form opens above the list. |
| D2 | Look at the form | It asks for a **month**, not a start date and an end date. |
| D3 | Add a budget for Dining this month | It appears under this month's heading. |
| D4 | Add a second Dining budget for the same month | Refused: there is already one, edit that instead. |
| D5 | Check the budgeted limit after D4 | Unchanged. A refused budget must not add to the total. |
| D6 | Spend up to exactly 80% of a budget | It reads "near limit", not "limit reached". |
| D7 | Spend exactly 100% | It reads "limit reached". |
| D8 | Use the month arrows | Last month's budgets appear, and the heading names the month. |
| D9 | Copy last month's budgets | Missing ones are created. Ones that already exist are left alone. |
| D10 **by hand** | Look at a row of budget cards | They are the same height, and Edit and Delete line up across the row. |

## 5. Bills

| # | Do this | What should happen |
|---|---|---|
| E1 | Open Bills | Overdue, due soon and upcoming are each grouped and labelled. |
| E2 | Mark a bill paid | A transaction is created for it, and the due date moves on. |
| E3 | Skip a bill | The due date moves on, and no transaction is created. |
| E4 | Add a bill due in three days | It appears under due soon. |

## 6. Saving goals

| # | Do this | What should happen |
|---|---|---|
| F1 | Open Saving goals | Each goal shows its status, what is saved and the percentage. |
| F2 | Look at a goal with a target date | It shows how much to save each month to get there. |
| F3 | Add a transaction linked to a goal | The goal's progress goes up by that amount. |
| F4 | Change a goal to Achieved | The card shows it, and the totals exclude it where they should. |
| F5 **by hand** | Look at a row of goal cards | Nothing overlaps. Long amounts do not run into the next label. |

## 7. Reports

| # | Do this | What should happen |
|---|---|---|
| G1 | Open Reports and pick a range | Totals appear for income, spending and saving. |
| G2 | Check the spending total | Money put toward a goal is counted as saving, not spending. |
| G3 | Switch between day, week and month | The grouping changes and the totals stay the same. |
| G4 | Pick a range with nothing in it | It says so. It does not show zeros as if they were data. |

## 8. Alerts

| # | Do this | What should happen |
|---|---|---|
| H1 | Look at the bell | The count matches the number of alerts. |
| H2 | Open the bell | Budgets near or over, bills due or overdue, each with its own line. |
| H3 | Dismiss one, then reload | It stays dismissed, and the count is one lower. |
| H4 | Open and close it with the keyboard | Enter opens it, Escape closes it. |
| H5 | Sign in as a brand-new account | The list is empty, not an error. |

## 9. Settings and the account

| # | Do this | What should happen |
|---|---|---|
| I1 | Change the display name | The menu and the dashboard greeting update at once. No signing in again. |
| I2 | Change the password with the wrong current one | Refused, and the password does not change. |
| I3 | Change the password properly | The new one works at the next sign-in. The old one does not. |
| I4 | Try a weak new password | Refused, with a reason. |
| I5 | Switch the theme, then reload | The choice is kept. |
| I6 | Delete the account with the wrong password | Refused. |
| I7 | Delete the account properly | Sign-in fails afterwards, and the old token stops working. |
| I8 | Check another account after I7 | Their data is untouched. |

## 10. One account cannot see another

| # | Do this | What should happen |
|---|---|---|
| J1 | Sign in as Priya and look at every page | None of Alex's rows appear anywhere. |
| J2 | Ask for one of Alex's rows by id | Not found. Not "forbidden", which would confirm it exists. |
| J3 | Sign out, then press Back | The app does not show the previous account's screen. |

## 11. On a phone

| # | Do this | What should happen |
|---|---|---|
| K1 **by hand** | Open each page at phone width | No sideways scrolling. |
| K2 | Use the tab bar | Home, Transactions and Budgets are in the bar. More holds Bills, Saving goals, Reports and Settings. |
| K3 | Check the bell | It is on screen and it opens. |
| K4 **by hand** | Tap through adding a transaction | Every control is big enough to hit, and the keyboard does not cover the field. |

## 12. Nothing broken underneath

| # | Do this | What should happen |
|---|---|---|
| L1 | Watch the browser console through a full run | No JavaScript errors. |
| L2 | Watch the network tab | No 500s. A 401 after signing out is expected. |
| L3 | Check every form field | Each one has a label. |
| L4 | Stop the backend, then use the app | Each page says it cannot reach the server. Nothing shows a blank panel or a stack trace. |

---

## Recording a run

Copy the table below into a new `docs/test-results-<date>.md`, mark each line,
and give every failure a priority.

| Priority | Means |
|---|---|
| **Serious** | The demo cannot go ahead, or data is wrong on screen. Fix before the release. |
| **Normal** | Wrong, but there is a way round it. Fix if there is time. |
| **Minor** | Cosmetic. Write it down and move on. |

The last run is in
[`docs/test-results-week12.md`](test-results-week12.md).
