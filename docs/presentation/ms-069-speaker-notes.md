# MS-069 slides: the problem, use cases, how the app is built, database design

Slide text and speaker notes for
[`ms-069-problem-usecases-architecture-database.pptx`](ms-069-problem-usecases-architecture-database.pptx),
so the team can review the wording in a pull request. If you change a slide,
change it here too.

About 12 minutes at roughly one minute per slide. Facts are taken from `main`
as of 2026-11-16 (bills, search and paging, reports, the week 9 hardening).

---

## 1. MoneySmart

**On the slide**

- The problem, who it is for, how the app is built, and how the data is stored
- S M Abdullah Ahsan | PRJ666 Group 2 | Final presentation

**Say**

Hi, I'm Abdullah. In my part I cover four things: the problem MoneySmart solves, who uses it and what they do with it, how the app is built, and how we designed the database. My teammates then show the app itself in the demo. I will keep it short so there is time for questions.

---

## 2. The problem

**On the slide**

- Everyday money is spread across bank apps, receipts and spreadsheets.
- Most people only find out they overspent after the month is over, when it is too late to change anything.
- MoneySmart puts it in one place and answers these questions at a glance:
- Where did my money go this month?
- Am I about to go over my budget?
- Am I on track for my saving goal?
- Which bill is due next?

**Say**

The problem is simple and very common. People's money is spread over a bank app, a credit card app, receipts and maybe a spreadsheet. Nothing tells them they are close to their limit while there is still time to react, so they find out at the end of the month. These four questions are what our users could not answer quickly. Every screen in MoneySmart exists to answer one of them: the dashboard and reports answer where the money went, budgets and warnings answer the second, saving goals the third, and the bills page the fourth.

---

## 3. Who it is for, and what it is not

**On the slide**

- Our user: one person looking after their own money, for example a student or a young worker who can download their bank statements.
- Demo accounts: Alex (three months of history); Priya (a second user, to show data stays private).
- Left out on purpose:
- Connecting to banks: users import a CSV or Excel file instead
- Investments and stocks: budgeting and saving only
- Business or shared household accounts: one person, one account
- Professional financial advice: the app gives summaries, not advice

**Say**

Our user is one person managing their own money. We had students and young workers in mind, people who can download a statement from their bank but do not want to build a spreadsheet. For the demo we have two accounts: Alex, who has three months of history, and Priya, who exists to prove one user never sees another user's data. On the right is what we left out on purpose, and these limits were written into our project scope at the start. We do not connect to banks, because that needs bank agreements and security reviews far beyond a course project, so users import a file instead. No investments, no business or shared accounts, and no professional advice.

---

## 4. What a user can do

**On the slide**

- Sign up and sign in: Email and password
- Record transactions: Add, edit and delete income and expenses
- Import a statement: CSV or Excel; bad rows listed with a reason
- Search the history: Search box, filters, Load more
- Set monthly budgets: Warning at 80%, limit reached at 100%
- Save toward goals: Progress from linked transactions
- Track bills: Overdue, due soon; mark paid or skip
- See reports: By day, week or month; export to CSV

**Say**

These are the main use cases, and each one is a page in the app. A user signs up, then records money coming in and going out, either one at a time or by importing a whole bank statement. They can search their history, set a budget for each category per month, save toward goals, keep track of recurring bills, and look at reports. The dashboard pulls all of this together, with a spending summary in plain words and an estimate for next month. Everything a user sees belongs only to them. An in-app alerts list is being built now and is not part of this list yet.

---

## 5. Import a statement, start to finish

**On the slide**

1. Choose a file: CSV or Excel, up to 2 MB and 5,000 rows
2. Every row is checked: date, amount, type, category
3. Good rows are saved: bad rows and duplicates come back with the reason
4. Unknown categories: are saved as "Other"
5. Everything updates: dashboard, budgets and warnings
- One bad row never stops the good ones, and the user is told exactly which row to fix.

**Say**

Here is one use case from start to finish, because importing is where most of the work went. The user picks a CSV or Excel file downloaded from their bank. The backend checks every single row: is the date real, is the amount a plain positive number, is the type income or expense. Good rows are saved. Bad rows, and rows that duplicate something already saved, are listed back with the row number and the reason. A category we do not recognise is saved as Other rather than refused. Then the dashboard, budgets and warnings all reflect the new data straight away, because they are calculated from the transactions. The key design choice: one bad row never blocks the rest. Files are limited to 2 MB and 5,000 rows so one upload cannot slow the app down for everyone.

---

## 6. How the app is built: three parts

**On the slide**

- Frontend: React 19 + Vite. Pages, forms and charts in the browser.
- Backend: Python + FastAPI. Checks the login, checks the input, runs the SQL.
- Database: Neon Postgres. 5 tables and 2 views; the one place data lives.
- Frontend -> backend: JSON + login token. Backend -> database: SQL.
- On a laptop: Vite serves the pages and forwards /api to FastAPI on port 8000, so it looks like one website.
- Online (prepared, not live yet): two Render services described in render.yaml; the frontend is told the backend's address.

**Say**

The app has three parts, and each has one job. The frontend is React, built with Vite. It only draws pages and sends requests; it never talks to the database. The backend is Python with FastAPI. Every request goes through it: it checks who you are, checks that the input makes sense, and runs the SQL. The database is Postgres, hosted on Neon. It holds everything, and as I will show, it also enforces its own rules. On a laptop, Vite forwards anything starting with /api to the backend, so the browser sees one website and we need no extra setup. For going online we prepared two Render services in render.yaml; that deployment is still to do. We picked these tools because they are widely used and well documented, FastAPI checks input and writes API documentation for us, and Neon gives a free real Postgres with branches, so we can test on a copy.

---

## 7. How one request travels

**On the slide**

- Example: Alex adds a $20 Dining expense
1. The form sends the request with Alex's saved login token
2. FastAPI reads the token to get Alex's user id; the request never names a user
3. The input is checked: amount over 0, category from the fixed list, a real date
4. One SQL insert, with Alex's user id, saved in one transaction
5. A JSON reply comes back and the list updates
6. Budgets add up Dining again; past 80% a warning appears
- Request: POST /api/transactions, Authorization: Bearer <token>, body {"type": "EXPENSE", "amount": "20.00", "category": "Dining", "occurred_on": "2026-11-16"} -> 201 Created

**Say**

This is how one request travels through all three parts. Say Alex adds a 20 dollar Dining expense. The form sends a POST request with the token Alex got at sign-in. FastAPI reads the token and gets Alex's user id from it. This matters: no request ever says which user it is for, so nobody can ask for someone else's data by changing a number. Then the input is checked: the amount must be above zero, the category must be on our fixed list, the date must be real. Only then is one row inserted, tagged with Alex's id. The reply comes back as JSON and the page updates. Nothing stores the budget total, so the next time budgets are read, Dining is added up again from the transactions, and if Alex has now passed 80 percent, the warning appears. On the right is the actual request, the same thing you can try in FastAPI's /docs page.

---

## 8. Sign-in, and keeping each user's data private

**On the slide**

- Passwords are never stored: only a bcrypt hash, which is slow to guess
- A signed login token (JWT): sent with every request; expires after 60 minutes
- Every query is filtered by the token's user: someone else's id gives 404, as if it did not exist
- 5 wrong passwords, then a 15 minute pause: stops a script guessing passwords
- Weak passwords refused: length plus a list of common ones
- SQL is always parameterised: and security headers go on every response
- 438 automated backend tests pass on main. They run on a local copy of the database, never on Neon.

**Say**

Because this is money, privacy comes first. We never store a password, only a bcrypt hash, which is deliberately slow so a stolen hash is hard to crack. Signing in gives a signed token, a JWT, that expires after an hour. The most important rule is the third one: every query is filtered by the user id inside the token. If you ask for another user's record you get 404, so we do not even confirm it exists. In week 9 we tested the app the way an attacker would and added: a pause after five wrong passwords, refusing very common passwords, and security headers. SQL always uses parameters, so typed text can never become a command. All of this is covered by 438 automated tests, which run against a local database so they can never touch real data. One limit we are honest about: signing out deletes the token in the browser, but a copied token works until it expires.

---

## 9. Database design: five tables

**On the slide**

- users: id, email (unique), password_hash. One user owns many rows in each table below.
- transactions: user_id, type, amount, category, occurred_on, savings_goal_id (optional)
- savings_goals: user_id, name, status, target_amount, target_date
- bills: user_id, name, amount, frequency, next_due_on, savings_goal_id (optional)
- budgets: user_id, category, amount, period_start, period_end, alert % (default 80)
- schema_changes: a small sixth table, which numbered change files this database has run
- 2 views, nothing stored: budget_progress and savings_goal_progress add up transactions each time

**Say**

This is the whole database. Users at the top owns everything: each user has many transactions, saving goals, bills and budgets, and every one of those rows carries a user_id. Transactions are the basic fact: one movement of money. A transaction can optionally be linked to a saving goal, shown with the orange arrow, and that is how goal progress is counted. Bills are recurring payments like rent or a phone plan; paying one creates an ordinary transaction, which can also go toward a goal. Budgets are not linked by an id at all: a budget is a rule, a limit for one category in one month, and any expense with the same category in that month counts toward it automatically. So the user never has to attach an expense to a budget. The small sixth table, schema_changes, is not app data; it records which change files the database has run, which I explain in a moment. The two views add up progress for budgets and goals every time they are read.

---

## 10. Rules the database enforces, and why

**On the slide**

- Money is NUMERIC(12,2) and always above 0: Exact cents, no rounding drift. The type column (INCOME or EXPENSE) gives the direction, so no minus signs to get wrong.
- One budget per category per month: A whole-month check plus UNIQUE(user, category, month). Fixed a bug where overlapping budgets doubled the limit (change 002).
- Progress is worked out, never stored: Views add up the transactions, so a total can never go out of date.
- Delete a user: their rows go too (CASCADE): Delete a goal: the money records stay, just unlinked (SET NULL).
- Fixed lists checked in the database: type, goal status, bill frequency. Unique email, goal name and bill name per user.

**Say**

The database does not trust the app; it checks its own rules, so even a bug or someone typing SQL by hand cannot store bad data. Money uses an exact decimal type, never floating point, and is always positive; the type column says which way it moved. One budget per category per month: this one has a story. In week 9 the professor found that two overlapping Dining budgets could both count as current, so the limit on screen doubled. We fixed it in the database itself with change 002. Progress for budgets and goals is never stored, it is added up from the transactions, so it cannot go stale when someone edits an expense. Deleting a user removes all their rows, but deleting a goal never deletes money records; they just lose the link. Fixed lists like income or expense are CHECK rules on text columns, which are easier to extend later than a custom type.

---

## 11. Changing the live database safely

**On the slide**

- schema.sql: builds a local copy from nothing. It starts with DROP TABLE, so it is never run on Neon.
- changes/NNN_*.sql: small numbered steps that only add or change. apply_db_changes.py runs the missing ones, each in one transaction, and records it in schema_changes.
- The changes so far: 001 keep a list of the changes this database has run; 002 a budget covers one whole month; 003 add the bills table.
- Look, apply, check with python scripts/apply_db_changes.py: look -> --apply -> look again

**Say**

Once real accounts exist, you cannot rebuild the database to change it. So we keep two things apart. schema.sql builds a fresh local copy for development and tests; it starts by dropping every table, so it is never run on Neon. The live database changes only through small numbered files. Each one only adds or changes things. A script, apply_db_changes.py, compares the files with a table called schema_changes, runs only the missing ones in order, and runs each file in one transaction: if it fails, nothing from that file is saved. It also refuses files that drop or empty a table, or have gaps in the numbering. So far there are three changes: 001 creates that list, 002 is the whole-month budget rule, and 003 adds bills. The routine is three commands: look, apply, then look again and it should say nothing to apply. A test checks that schema.sql and the folder always agree.

---

## 12. In short

**On the slide**

- A real problem: people learn they overspent when it is too late
- A simple build: React, FastAPI, Postgres; each user's data tied to their token
- A database that protects itself: rules in the tables, changes in numbered steps
- Questions?
- Next: my teammates show the app

**Say**

To sum up: the problem is that people find out about overspending too late. The build is three simple parts, and every piece of data is tied to the user in the login token. The database checks its own rules and only changes through numbered, recorded steps. Work still going on: an in-app alerts list is being built right now. Next, my teammates will show the app itself. I am happy to take questions about the design or the database.

---

## Likely questions

| Question | Short answer |
|---|---|
| Why not connect to the bank directly? | It needs agreements with banks and security reviews; agreed as out of scope at the start. Importing a CSV or Excel file gives the same data. |
| Why FastAPI and not Node? | The team knew Python; FastAPI checks input from the model definitions and writes the `/docs` page for us. |
| Why is goal progress not a column? | It would be a second copy of the truth. When a contribution is edited or deleted a stored number goes stale; a view cannot. |
| Why no foreign key from transactions to budgets? | A budget is a rule (category + month), not a container. Matching by category and date means the user never has to attach an expense to a budget. |
| What happens if a change file fails on Neon? | It runs in one transaction, so nothing from that file is saved and the script stops. We fix it with a new pull request. |
| Can one user see another's data? | No route takes a user id from the request; every query uses the id in the token. Tested in `test_two_users.py` and checked in the demo with Priya. |
| What would you improve next? | A way to cancel a token on sign-out, a throttle on sign-up, and the in-app alerts list now in progress. |
