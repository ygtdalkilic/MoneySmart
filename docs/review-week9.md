# Week 9 review: what the app let people do, and what it does now

Written after walking MoneySmart as a long list of different users — someone
mistyping a year, someone pasting out of a spreadsheet, someone guessing
another person's password, someone setting two budgets for the same thing —
and then checking each worry against the running app instead of guessing.

Everything below was **reproduced before it was changed**. The probe used is
in the pull request's history; the regression tests that keep each one fixed
are named per item.

---

## 1. The one the professor found

### A budget's "limit" grew on its own

**What happened.** A budget asked for a period *start* and a period *end*.
The uniqueness rule in the database was `(user_id, category, period_start)`,
which only looks at the start date. So these could both exist:

```
Dining   1 Nov – 30 Nov    $200
Dining  20 Oct – 18 Nov    $500
```

Both covered today, so the Budgets screen counted both as current. It showed
a **budgeted limit of $700** for what the user thought was a $200 budget, and
measured the *same* $100 expense against each of them.

**Reproduced** against a fresh account before any change was made.

**Fixed.** A budget now covers a calendar month and nothing else:

* the form asks for a **month**, chosen from a list — there is no way to type
  a half-month;
* the API takes `month: "2026-11"` and works the dates out itself. Two dates
  are still accepted from older callers, but only if they spell out exactly
  one whole month, otherwise 422 with a message saying so;
* the database refuses anything else (`budgets_period_is_whole_month`), so it
  holds even for someone writing SQL by hand;
* with months, the existing uniqueness rule *becomes* "one budget per
  category per month", and a second one answers **409** with "There is
  already a budget for this category in that month. Edit that one instead."

**Existing data.** `docs/database/changes/002_budgets_cover_whole_months.sql`
squares off periods already stored. A ragged budget moves to the month it
starts in. If two then land in the same month, the most recently changed one
is kept and the other is copied to `budgets_replaced_by_month_rule` first, so
nothing is destroyed. Both paths were tested against a copy of the old schema
with bad rows in it.

*Tests:* `test_budget_months.py` (22), including
`test_the_budgeted_limit_cannot_be_inflated_by_overlapping_budgets`.

---

## 2. Where the "add" form lives

Every list page put its form at the **bottom**, under everything else.
Someone who opens Budgets usually came to set one. Transactions, Budgets and
Saving goals now open with the form, then the list.

On Budgets the order is **Add budget → Budget warnings → Budgets**. The form
is one compact row, so the warnings panel is still on the first screen.

---

## 3. Things the screens got wrong

| What | Why it looked wrong | Now |
|---|---|---|
| `Remaining $3,500.00Timeline 270d left` | Stat pairs were side by side with `space-between`; a long amount ran into the next label | Label above value, so no length can collide |
| Edit/Delete in different places per card | Cards ended wherever their content did | Cards fill the grid row, footers pinned to the bottom |
| `Delete` dropping onto its own line | Footer was a wrapping flex row and the word "Status" pushed it over | Footer is a 3-column grid; the select takes the slack |
| `$1,370.00` and `$315.00` looking different sizes | Same 48px, but one monospace and one not | Both monospace |
| "November 2026 Current" jammed against the text above | `.period-heading` had no CSS at all | Spacing and alignment added |
| Notes rendering as empty-looking input boxes | Styled as a filled rounded box, the shape of a text field | Quiet text with a rule down the left |

---

## 4. What the API accepted that it should not

Each row was confirmed against the running app, then fixed, then confirmed
again. The probe went from **12 findings to 1**, and the remaining one is
deliberate (HSTS is not sent over plain HTTP, because it would pin a
developer's browser to HTTPS for all of `localhost`).

| # | A user who… | Used to get | Now |
|---|---|---|---|
| 1 | signs up with `password` | accepted | refused |
| 2 | signs up with `12345678` | accepted | refused |
| 3 | signs up with `aaaaaaaa` | accepted | refused |
| 4 | signs up with `moneysmart` | accepted | refused |
| 5 | guesses a password 12 times | 12 × 401, no pause | 5 × 401, then **429** with `Retry-After` |
| 6 | types a $9,999,999,999.99 coffee | stored | refused, "must be 99,999,999.99 or less" |
| 7 | pastes `1e5` from a spreadsheet | stored as **100000.00**, silently | refused, "must be a plain number" |
| 8 | mistypes the year as `1000` | stored, poisoning every total it appeared in | refused, "on or after 1900-01-01" |
| 9 | sets a budget limit of ten billion | stored | refused |
| 10 | sets a goal target of ten billion | stored | refused |
| 11 | reads any API response | no security headers at all | 5 headers on every response |
| 12 | is served over HTTPS | no HSTS | HSTS, and only over HTTPS |

On passwords: the rule is **length plus a blocklist**, not "one capital and a
symbol". Composition rules push people to `Passw0rd!` and buy little. What is
refused is the short list a script actually tries first, passwords with fewer
than four distinct characters, and simple runs like `abcdefgh`.

On the throttle: it counts in **this process's memory**, keyed by email *and*
caller, so guessing at one account cannot lock a stranger out of theirs. That
is the right size for one web service. It is written down in
`app/rate_limit.py` that a second instance would keep its own count, so this
needs a shared store before scaling out.

*Tests:* `test_hardening.py` (31).

---

## 5. Checked and already correct

Worth recording, so nobody spends time re-checking:

* **One account cannot reach another's rows.** Every query filters on the
  user id from the token; no route takes a user id from the request. Linking
  a transaction to someone else's goal answers 404, not 403 — it does not
  even confirm the goal exists.
* **CSV export already defuses spreadsheet formulas.** A note of
  `=HYPERLINK(...)` exports as `'=HYPERLINK(...)`.
* **Import is bounded**: 2 MB and 5,000 rows, both refused with a clear
  message rather than a timeout.
* **SQL is parameterised everywhere.** The one place SQL is assembled from
  text (`/reports`) picks fragments from a fixed dictionary and types the
  input as a `Literal`.
* **Login does not reveal which emails exist** — same message and a dummy
  hash check for an unknown address, so the timing matches too.
* **A bad UUID in a path** gives a clean 422, not a stack trace.
* **Future-dated transactions and past-dated goals** are already refused.
* **The database degrades politely**: an unreachable database is a 503 with a
  sentence, not a 500 with a trace (added in week 6).

---

## 6. Found, not fixed — for the team to pick up

Deliberately left, because each belongs to someone else's task or needs a
decision rather than a patch.

| Priority | What | Why it matters | Suggested owner |
|---|---|---|---|
| High | **No pagination on any list endpoint.** `GET /transactions` returns everything. | With the 5,000-row import, one account can make every page load slow. | **MS-100** (search + paging) already covers this |
| High | **Signing out cannot revoke a token.** It is discarded by the browser; a copied token stays valid until it expires (60 min). | A token taken from a shared machine keeps working. | Needs a decision: short expiry + refresh, or a deny-list |
| Medium | **Anyone can create unlimited accounts.** Registration has no throttle. | A script could fill the database. | Same throttle as login would do it |
| Medium | **No email verification.** Any address can be claimed. | Someone can sign up as another person's address. | Out of scope for the course, worth saying out loud |
| Medium | **Money is summed as `float` in the spending summary.** | Cents can drift on large histories; the rest of the app uses `Decimal`. | Small, self-contained fix |
| Low | **`date.today()` is the server's date.** A user several time zones away sees "this month" change at the wrong hour. | Month boundaries in a budgeting app. | The screens already send their own date to `/budgets/warnings`; the rest could follow |
| Low | **`budgets_replaced_by_month_rule` is never cleaned up.** | It is an audit trail from change 002, harmless but permanent. | Drop it in a later change file once the result has been checked |
| Low | **No record of who changed what.** | Nothing to look at after a surprise. | Only matters if this ever holds real money |

---

## How this was checked

1. Read the data model and the API first, looking for rules that exist in one
   layer but not the next — which is exactly where the budget bug lived.
2. Wrote a probe that signs up and then tries the awkward things: bad
   passwords, repeated guesses, absurd amounts and dates, another user's ids,
   formula-shaped notes, missing headers.
3. Reproduced each finding before changing anything, so the fix could be
   shown to work rather than assumed.
4. Wrote a regression test per finding, then re-ran the probe.

**Suite: 330 tests.** 277 existing (all still passing, with the budget ones
updated to months), plus 22 for the month rule and 31 for the limits above.
