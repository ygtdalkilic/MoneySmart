# Test run, 23 November 2026 (MS-059, MS-075)

The checklist in [`docs/test-checklist.md`](test-checklist.md), run against
the app on this laptop: the backend on port 8000 and the frontend on port
5173, both on `main` at `3d9a8ec`, with the demo data freshly reset.

**Result: 82 of 82 lines pass. One real bug was found and fixed during the
run (MS-067, below). Two minor notes at the end.**

| What was run | Lines | Pass | Fail |
|---|---|---|---|
| `qa/checklist.mjs` — every page and feature | 35 | 35 | 0 |
| `qa/verify-done.mjs` — the acceptance wording of the Complete tasks | 24 | 24 | 0 |
| `qa/edges.mjs` — empty account, phone width, menu, alerts, totals | 23 | 23 | 0 |
| `backend/tests` — the automatic tests | 629 | 629 | 0 |

Every failure below was looked at on the screen before anything was changed.

---

## What the run covered

Sign-in and being kept out. All seven pages, with data and on a brand-new
account with none. Adding, filtering, searching, editing, deleting and
exporting transactions. Budgets by month, the duplicate rule, copying last
month. Bills and their groups. Goals and their progress. Reports. The alerts
bell. Settings: display name, password, theme, deleting the account. One
account against another. Phone width. The browser console and the network
tab throughout.

---

## Checking the tasks that are marked Complete

Each one was checked against the wording in the schedule, not just "does the
page load".

| Task | What the schedule asks for | Result |
|---|---|---|
| MS-092 Change password | Wrong current password gives 400; the new one works at login and the old one fails | Pass. A weak new password is also refused. |
| MS-093 Delete my account | Wrong password gives 400; login fails afterwards; other users untouched | Pass. The old token stops working straight away as well. |
| MS-101 Alerts API | Every alert kind tested on its boundary; an empty user gets an empty list | Pass. Exactly 80% gives NEAR, exactly 100% gives OVER, 79.99% gives neither. |
| MS-102 Alerts bell | Count matches; dismiss sticks after reload; keyboard works | Pass. 3 on the bell against 3 from the API; Enter opens, Escape closes. |
| MS-105 Copy budgets | The button creates the missing budgets and skips existing ones | Pass. An existing budget kept its own amount and was not overwritten. |
| MS-104 Goals monthly line | Numbers tested; the card shows the line | Pass. |
| MS-098 Bills page | All groups show; mark paid works | Pass. Marking a bill paid created exactly one transaction. |
| MS-091 Login protection | Five wrong passwords in a minute gives a plain 429; a good login resets it | Pass. Five 401s, then 429, with a message in plain English. |
| MS-106 Install on a phone | The manifest and icons | Pass. The manifest is served and names three icons. |
| MS-062 Accessibility | Every form field has a label | Pass, on all seven pages. |
| MS-077 Data consistency | Budget totals and goal progress match the transactions | Pass. Checked by summing the rows and comparing: 4 budgets and 4 goals all agree. |

---

## The bug this run found (MS-067)

**Two people sharing a browser wiped each other's dismissed alerts.**
Priority: **normal**. Found by hand while checking the alerts screen, then
reproduced, then fixed.

What happened, with real numbers:

```
1. Alex signs in          bell: 4 need attention
2. Alex dismisses one     bell: 3 need attention
3. Priya signs in         bell: nothing needs attention
4. Alex signs back in     bell: 4 need attention   <- his dismissal is gone
```

Why. Dismissed alerts are remembered in the browser under one key,
`moneysmart.dismissedAlerts`, for the whole browser rather than per account.
The list is pruned on every load: any remembered key that is not in the
*current* user's alerts is dropped, so that an alert which goes away and
comes back is shown again. Those two together mean Priya signing in drops
every one of Alex's keys, because none of them belong to her.

It also left Alex's budget and bill ids in storage where the next person to
use the browser could read them.

The fix. The key now carries the account id
(`moneysmart.dismissedAlerts:<user id>`), so each account keeps its own list
and the pruning only ever looks at that account's alerts. The same was done
for the record of which alerts have already been shown as notifications.
Signing in also clears the old shared key, so nothing is left behind.

After the fix, step 4 shows 3, not 4. `qa/edges.mjs` now runs that exact
sequence, so it cannot come back.

This is the only fault the run found in the menu, the settings screen or the
alerts screen, which is what MS-067 covers.

---

## Eight lines that failed at first, and were not bugs

Worth writing down, because the obvious reading of a red line is "the app is
broken", and that was wrong every time here. The interface was reworked in
the `rework/daily-driver` branch, and the first version of the checklist
still described the older one.

| What failed | What was actually true |
|---|---|
| "the budgets page opens with the add form first" | Add budget is a button in the page header that opens the form above the list. A deliberate change, and a tidier one. |
| "the budget warnings panel lists the over and near budgets" | The warnings moved into the alerts bell. Nothing was lost: `BUDGET_OVER` and `BUDGET_NEAR` are both there, and `/budgets/warnings` still answers. |
| "a transaction can be added" | The add form is behind a button now, so it has to be opened first. |
| "the category filter narrows the list" | It does. The list is not a table any more, so counting `tbody tr` found nothing. 34 rows become 8, and the control shows Dining. |
| "the display name can be changed" | It can. Save is disabled until the name actually changes, and the checklist had filled the wrong field. |
| "signing out returns to the login page" | It does. The button is labelled for screen readers rather than carrying visible text. |
| "the menu can be opened on a phone" | There is no hamburger. The phone layout is a tab bar, with More holding Bills, Saving goals, Reports and Settings. All four are reachable. |
| "a report total equals the transactions in that range" | The report was right and the check was naive. Money put toward a goal is saving, not spending: income 10,050, spending 5,648.56, saved 2,950. Summing every expense row ignores that rule. |

Each one was confirmed by looking at the screen or the API before the check
was changed. The checklist now describes the app as it is.

---

## Minor notes

Neither blocks the release. Both are written here so they are not lost.

1. **Seven stray duplicate files were on the test machine**, named like
   `test_consistency 2.py` and `useConfirm 2.jsx`. They are byte-identical
   copies, the kind macOS makes, and they were never committed. Two of them
   sat in `backend/tests`, where pytest's `test_*.py` pattern matched them,
   so the suite collected 668 tests instead of 629 and ran 39 of them twice.
   They were moved out of the way. If `pytest` reports more than 629 tests,
   look for files with a space and a number in the name.
2. **A checklist run changes the demo data.** It adds a transaction, which
   moves the Dining budget from 85% to over its limit, and the alert for it
   changes kind. Reset the demo data before each run. This is written at the
   top of the checklist and in `qa/README.md`.
3. **`qa/` installs its own copy of Playwright**, about 150 MB, separate from
   `frontend/`. That keeps a test-only dependency out of the app's build.
   MS-096 (one automatic browser test in CI) could use these scripts rather
   than start again.

---

## What this does not cover

Said plainly, so nobody reads a green run as more than it is.

- **The online app.** Everything here ran against the backend and frontend on
  this laptop. MS-076 covers the hosted version.
- **Real phones.** Phone width was checked in a desktop browser at 390px.
  Tapping, the on-screen keyboard and Add to Home Screen need a real device.
- **More than one person at once.** Every check used one browser.
- **Long-term behaviour.** Sessions expiring after an hour, and months
  turning over, are both marked "by hand" in the checklist and were not
  waited out.
