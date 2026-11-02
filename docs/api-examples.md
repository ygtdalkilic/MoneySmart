# API examples (MS-022)

What each screen sends to the backend and what comes back, with example values. Screen builders can copy these as fake data. The export and budget-warning replies were captured from the seeded local database (Alex). The spending-summary and import examples have the real shape of the reply, with made-up numbers.

Conventions that apply everywhere:

- **Signed in.** Every request except register/login carries `Authorization: Bearer <token>`. The token comes from `POST /auth/login` (`{"access_token": "...", "token_type": "bearer"}`). No request ever sends a user id: the backend reads the user from the token.
- **Errors** look like `{"detail": "readable message"}`. Common codes: `400` rule broken, `401` not signed in or token expired, `404` not found (also used for another user's data), `409` conflict, `422` a field has the wrong shape (`detail` is then a list).
- **Money** is a positive number with at most 2 decimals. `type` (`INCOME` or `EXPENSE`) says which way the money moved.
- **Dates** are `YYYY-MM-DD`.
- **Categories** come from a fixed list (MS-052), the same one the dropdowns show (`backend/app/categories.py`, `frontend/src/categories.js`):
  - Expenses: `Groceries`, `Dining`, `Transport`, `Entertainment`, `Utilities`, `Rent`, `Shopping`, `Health`, `Savings` (money put toward a goal), `Other`.
  - Income: `Salary`, `Freelance`, `Gift`, `Refund`, `Other`.
  - Budgets: the expense list without `Savings`.

  Spaces and capitals don't matter: `" dining "` is saved as `Dining`. Any other name is refused with `422` (`category must be one of: ...`), and a category from the other type's list with `400` (`Salary is not an expense category. Choose one of: ...`). Only the import is more forgiving: see below.

---

## 1. Import transactions (new: MS-027 backend, MS-028 screen)

`POST /transactions/import`, sent as a file upload (`multipart/form-data`, one field named `file`). The screen sends the file as it is; it does not convert it. The backend needs `python-multipart` for uploads and `openpyxl` for Excel files (both in `backend/requirements.txt`).

### The file

CSV (`.csv`, UTF-8) or Excel (`.xlsx`, first sheet). The first row is the header. The columns are the same ones the export writes, so an exported file can be imported again.

| Column | Required | Rule |
| --- | --- | --- |
| `date` | yes | `YYYY-MM-DD` (an Excel date cell also works). Not in the future. |
| `type` | yes | `INCOME` or `EXPENSE` (any capitals). |
| `category` | yes | A name on the category list for the row's type; spaces and capitals don't matter. Anything else is saved as `Other` and listed under `changed`. |
| `amount` | yes | Greater than 0, up to 2 decimals, e.g. `12.50`. A minus sign is refused. |
| `payment_method` | no | Up to 30 characters. |
| `saving_goal` | no | The **name** of one of the user's own goals. Only on an `EXPENSE`. Unknown name: that row is refused. |
| `note` | no | Up to 255 characters. |

Extra columns are ignored. Column order does not matter, only the header names.

```csv
date,type,category,amount,payment_method,saving_goal,note
2026-10-01,INCOME,Salary,2500.00,Bank Transfer,,October pay
2026-10-02,EXPENSE,dining,18.40,Debit,,Lunch
2026-10-03,EXPENSE,Savings,200.00,Bank Transfer,Emergency Fund,Monthly saving
2026-10-03,EXPENSE,Coffee,4.50,Debit,,not on the list
2026-13-45,EXPENSE,Groceries,60.00,Debit,,bad date
2026-10-04,EXPENSE,Transport,,Debit,,missing amount
```

### Reply when the file could be read: `200`

Good rows are saved. Bad rows are not, and each is listed with its row number and the reason. Saved rows whose category was not on the list are listed under `changed`, so nothing is renamed without the user seeing it. `row` is the row as the user sees it in a spreadsheet: the header is row 1, so the first transaction is row 2.

```json
{
  "saved": 4,
  "rejected": 2,
  "errors": [
    { "row": 6, "reason": "date: not a valid date, use YYYY-MM-DD" },
    { "row": 7, "reason": "amount: is empty" }
  ],
  "changed": [
    { "row": 5, "change": "category \"Coffee\" is not on the category list, saved as Other" }
  ]
}
```

A category from the other type's list, such as `Salary` on an `EXPENSE` row, is also saved as `Other`, with the change `category "Salary" is not an expense category, saved as Other`. `changed` is `[]` when nothing was renamed.

A file where every row is bad still answers `200`, with `"saved": 0`. The screen shows the table either way.

Other reasons the screen may show:

| Reason (shortened) | When |
| --- | --- |
| `type: must be INCOME or EXPENSE` | anything else in the type column |
| `amount: must be greater than 0` | zero or negative |
| `amount: is not a number` | text such as `abc` or `$5` |
| `amount: can have at most 2 decimals` | for example `1.234` |
| `date cannot be in the future` | date after today |
| `category: is empty` | blank category (same wording for any empty required column) |
| `saving_goal: no goal with this name` | name not among this user's goals |
| `Only EXPENSE transactions can be linked to a savings goal` | goal on an INCOME row |
| `duplicate of an existing transaction` | same date, type, category, amount and note already saved |
| `duplicate of row 3 in this file` | same five values as an earlier row in the file |

### Reply when the whole file is refused: `400`

Nothing is saved.

```json
{ "detail": "Missing column(s): amount. Expected: date, type, category, amount (and optionally payment_method, saving_goal, note)." }
```

Other `400` messages: `Only .csv and .xlsx files are accepted.`, `The file is empty.`, `The file is larger than 2 MB.`, `The file has more than 5000 rows.`, `The CSV must be saved as UTF-8.`, `The file could not be read as Excel.` A missing token gives `401`.

---

## 2. Export transactions (MS-030, merged in PR #99)

`GET /transactions/export?type=EXPENSE&start_date=2026-09-01&end_date=2026-09-30&category=Dining`

Filters are the same as the list and all optional. The reply is a file download (`text/csv`, UTF-8 with a byte order mark so Excel shows accents), named `moneysmart-transactions-<today>.csv`. Text starting with `=`, `+`, `-` or `@` gets a leading `'` so a spreadsheet will not run it as a formula.

```csv
date,type,category,amount,payment_method,saving_goal,note
2026-09-20,EXPENSE,Groceries,50.05,Debit,,
2026-09-16,EXPENSE,Savings,300.00,Bank Transfer,Emergency Fund,Emergency fund
```

---

## 3. Budget warnings (MS-032, merged in PR #99)

`GET /budgets/warnings?active_on=2026-09-15`

`active_on` is optional (default: today). Only budgets whose period includes that day are checked. `alert_status` is `WARNING` (at or past the budget's own threshold, 80% unless changed) or `EXCEEDED` (100% or more). Over-limit budgets come first. Nothing to warn about gives `[]`.

```json
[
  {
    "id": "ad8a41ca-6bfb-4449-a0ff-acaec0b0453e",
    "category": "Transport",
    "amount": 150.0,
    "period_start": "2026-09-01",
    "period_end": "2026-09-30",
    "alert_threshold_percent": 75,
    "note": null,
    "spent_amount": 165.0,
    "remaining_amount": -15.0,
    "spent_percent": 110.0,
    "alert_status": "EXCEEDED"
  }
]
```

(Each item also has `user_id`, `created_at` and `updated_at`, the same fields as `GET /budgets`.)

---

## 4. Spending summary (MS-034, merged in PR #100)

`GET /spending-summary`, no parameters. Puts this month's total expenses so far next to last month's whole-month total. It describes, and never advises. (This month is only partly over, so it does not say "X% more or less".)

Enough data (when nothing has been spent yet this month, `summary` is "No spending recorded yet this month."):

```json
{
  "available": true,
  "current_month": 420.5,
  "previous_month": 380.0,
  "percent_change": 10.7,
  "summary": "So far this month you have spent $420.50; last month you spent $380.00 in total."
}
```

No spending last month, so there is nothing to compare (the screen shows its friendly "not available yet" message):

```json
{
  "available": false,
  "current_month": 55.0,
  "previous_month": 0.0,
  "percent_change": null,
  "summary": null
}
```

## 5. Next-month estimate (MS-054)

`GET /spending-summary/estimate`, no parameters. For each spending category, the average of the last 3 full calendar months (not counting the current month). It describes the numbers and never gives advice.

- Only expenses count. Income and money put toward a savings goal do not.
- A month with nothing in a category counts as $0 for that category.
- Months before the month of the user's first transaction are not counted. A new user with no full month of history gets `"available": false`.
- `jump` is filled in only when last month is both more than 50% and more than $50 above the month before it. Otherwise it is `null`.
- `estimate` and the amounts in `jump` are text with two decimals, so no cents are lost.

Enough data (this is the demo file `docs/import-samples/demo-story.csv`, read in October 2026; July has no records, so only August and September are averaged):

```json
{
  "available": true,
  "months": ["2026-08", "2026-09"],
  "categories": [
    {
      "category": "Rent",
      "estimate": "1100.00",
      "reason": "About $1,100.00 next month, based on your average for August-September.",
      "jump": null
    },
    {
      "category": "Dining",
      "estimate": "167.50",
      "reason": "About $167.50 next month, based on your average for August-September. Up from $95.00 in August to $240.00 in September.",
      "jump": {
        "from_month": "2026-08",
        "from": "95.00",
        "to_month": "2026-09",
        "to": "240.00",
        "percent": 152.6
      }
    }
  ]
}
```

Not enough history (the screen shows its friendly "not enough history yet" message):

```json
{ "available": false, "months": [], "categories": [] }
```
