# MS-064 — Bug hunt: log-in screens, import, transactions and bills

MS-064 asks for every `P1` and `P2` bug in these areas to be fixed. There were
no open `bug` issues for them on GitHub, so this was a hunt: read the code,
try the awkward cases through the API in tests, and read the screens' logic
for the usual mistakes. This is what was checked, what was found, and what was
left.

Priorities, as in MS-059:
**P1** data lost or wrong for everyone, or the app unusable.
**P2** wrong numbers or a broken feature in a normal situation.
**P3** an edge case, a crash on input nobody types by accident, or a poor
message.

---

## Results

**Backend: 452 tests passing** (438 before; 14 new).
**Frontend: 8 tests passing** (2 before; 6 new). `npm run lint` and
`npm run build` are clean.

Run with `cd backend && pytest` and `cd frontend && npx vitest run`.

---

## Bugs found

| # | Priority | Area | What happened | Fixed? |
|---|---|---|---|---|
| 1 | P2 | Transactions screen | The **By Category** view put "Other" income and "Other" spending in one group, added them together and showed the total with the sign of whichever came first | Yes |
| 2 | P3 | Spending summary | Money was turned into `float` before the maths, so the percentage could round the wrong way (week 9 review, section 6) | Yes |
| 3 | P3 | Import | A CSV with a quote that is never closed was accepted: the rest of the file ended up inside one note | Yes |
| 4 | P3 | Import | A NUL character in a CSV crashed the import with a 500 | Yes |
| 5 | P3 | Import | An Excel amount made by a formula (`11.299999999999999`, shown as 11.30) was refused for "too many decimals" | Yes |
| 6 | P3 | Transactions API | A huge `offset` (`99999999999999999999`) crashed the list with a 500 | Yes |
| 7 | P3 | Transactions and bills API | A NUL character in a note, payment method, bill name or search crashed the request with a 500 | Yes |
| 8 | P3 | Bills API | Paying or skipping a bill due in December 9999 crashed with a 500, because it has no next date | Yes |
| 9 | P3 | Transactions screen | Deleting from the **By Category** view did nothing visible when the delete failed | Yes |
| 10 | P3 | Log-in screens | A refused sign-up showed "password: **Value error,** Use a password with more variety in it" | Yes |
| 11 | P3 | Bills API | "Netflix" and "netflix" can both be added: the one-name-per-user rule ignores spaces but not capitals | **No** — see below |

No P1 was found.

### 1. "Other" income and spending mixed in the By Category view (P2)

Since MS-052, `Other` is on both the income and the expense list. The view
grouped rows by the category name only, so $100 of "Other" income and $30 of
"Other" spending became one group of $130, labelled as income or spending
depending on which row came first, and the "% of total expenses" bar counted
the income too.

**Fix:** the grouping moved to `frontend/src/transactionGroups.js` and groups
by type *and* category. Test: `transactionGroups.test.js`.

### 2. Spending summary added up in float (P3)

`app/spending_summary.py` turned both monthly totals into `float` before
working out the change. `float` cannot hold most cent values exactly
(202.10 is really 202.0999…), so $200.00 → $202.10, exactly +1.05%, came out
as 1.0% instead of 1.1%. The totals themselves still showed correctly, which
is why this is P3.

**Fix:** the maths stays in `Decimal` like the rest of the app, rounded half
up; only the reply turns into numbers, so the response shape is unchanged.
Test: `test_cents_do_not_drift_in_the_totals_or_the_percentage`, which fails
on the old code.

### 3. Unclosed quote in a CSV (P3, from an earlier test run)

`"Lunch` with no closing quote made Python's CSV reader read the line break
and every row after it into that one cell. The import then saved one row with
a note holding the rest of the file, and the rows below were lost without a
word.

**Fix:** the file is first read with the strict reader, which stops at the
end of the file inside an open quote. The whole file is then refused:
*Row 2 has a quote (") that is never closed, so the file could not be read.
Nothing was imported.* Any other quote oddity is still read leniently, as
before, and a properly closed quote can still hold a line break (both are
tested).

### 4 and 7. The NUL character (P3)

PostgreSQL cannot store the character with code 0. It cannot be typed into
the forms, but one sent to the API, or inside an uploaded file, reached the
database and came back as a 500.

**Fix:** a CSV containing one is refused as "not a plain-text CSV"; the
transaction and bill fields refuse it with a 422 naming the field
(`reject_nul` in `app/transactions.py`, also used by `app/bills.py`); and the
search and category filters refuse it with a 400. Tests: in `test_import.py`
and at the end of `test_edge_cases.py`.

The same crash is possible in the budget and saving-goal routes. They belong
to other owners, so they were left alone; `reject_nul` can be reused there.

### 5. Excel formula amounts (P3)

A spreadsheet amount made by a formula, such as `=A1*1.13`, is stored as
`11.299999999999999` even though Excel shows 11.30, and the row was refused.

**Fix:** `_cell` in `app/imports.py` rounds Excel numbers to 9 decimals before
reading them, which removes only that float noise. A real third decimal
(12.345) is still refused. Test: `test_an_excel_amount_with_float_noise_is_read_as_excel_shows_it`.

### 6. A huge paging offset (P3)

An offset too big for the database's whole-number type made the query fail.
**Fix:** `offset` is now at most 1,000,000 (far more than one person's
history) and anything larger is a 422, like any other bad paging value.

### 8. A bill due in December 9999 (P3)

The date form accepts 9999-12-30, but dates stop at 9999-12-31, so a bill
due then has no next date and pay or skip crashed. **Fix:** both now answer
400, *This bill's due date is too far in the future to move. Edit the date
first.*, and nothing is recorded (the test checks no transaction was saved
and the date did not move).

### 9. A failed delete in the By Category view (P3)

The List and Cards views show why a delete failed; the By Category view
ignored the error. It now shows it under the group.

### 10. "Value error," on the sign-up screen (P3)

A rule written in the backend comes back from Pydantic as
`Value error, <our message>`. `describeError` in `frontend/src/api.js` now
drops that prefix, so every screen shows only our own sentence. Test:
`api.test.js`.

### 11. Not fixed: bill names that differ only in capitals

The database rule `bills_no_duplicate_name` compares names exactly, so
"Netflix" and "netflix" are two bills. Fixing it properly needs a unique index
on `lower(name)`, which is a database change file and therefore a team
decision, not part of a bug-fix branch. It does no harm beyond a near-duplicate
card the user can delete.

---

## What was checked and found working

**Transactions (CRUD, filters, search, paging, export).** Another user's id
gives 404; an end date before the start date is refused; a future date is
refused on create and on edit; search treats `%`, `_` and `\` as plain text;
paging has no gaps or repeats on rows with the same date; export ignores
paging and holds every matching row; formula-like notes are escaped in the
export.

**Import.** Missing columns, upper-case `.CSV`, extra spaces in the header,
`$5.00`, `1,200.00`, `NaN`, `inf`, an unknown type, an unknown goal name and a
duplicate column all give a clear reason per row or per file.

**Bills.** Create, edit, pause and resume; pay with and without a body; pay
on a different date or amount; skip; the date rolling (weekly, month ends,
leap years); the four status groups measured from the browser's date; a
paused bill cannot be paid or skipped; a blank name and a null name are
refused.

**Screens.** Load more after changing a filter (a late page from the old
filter is ignored); double clicks on every submit and pay button (each is
disabled while saving); error messages shown on every form; the empty states
for "no data" and "no match".

---

## Not mine, noticed in passing

* `date.today()` on the server decides "in the future" for transactions and
  bill payments. A user far east of the server could be refused for paying
  "today". Already listed in the week 9 review (section 6, Low).
* The NUL character crash also exists in budgets and saving goals (see 4 and
  7 above).
