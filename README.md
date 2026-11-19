# MoneySmart

A full-stack budgeting and finance tracking application built with **React**, **Python/FastAPI**, and **NeonDB (PostgreSQL)**.

## Try it online

**https://moneysmart-web.onrender.com**: sign up with any email, or sign in
with the demo account `alex.demo@example.com` / `Password123!`.

| Part | Address |
|------|---------|
| App | https://moneysmart-web.onrender.com |
| API | https://moneysmart-api.onrender.com (health check: [`/health/db`](https://moneysmart-api.onrender.com/health/db)) |

* Hosted on Render's free plan, so the API sleeps after 15 minutes without
  visits. The first visit after that takes about a minute; before a demo, open
  `/health/db` a minute early.
* Every merge to `main` goes live by itself within a few minutes. How it is set
  up, and what to do when something breaks:
  [`docs/deployment-tryout.md`](docs/deployment-tryout.md).

---

## Project Structure

```text
MoneySmart/
│
├── frontend/          # React frontend
│
├── backend/           # Python/FastAPI backend
│   ├── app/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── .gitignore
└── README.md
```

---

## Prerequisites

Before setting up the project, make sure you have the following installed:

* **Git**
* **Node.js** and **npm**
* **Python 3.13**
* A **NeonDB** account/database
* **VS Code** (recommended)

---

# Setup

## 1. Clone the Repository

Clone the repository and navigate into the project directory:

```bash
git clone https://github.com/ygtdalkilic/MoneySmart.git
cd MoneySmart
```

---

## 2. Frontend Setup

Navigate to the frontend directory:

```bash
cd frontend
```

Install the required Node packages:

```bash
npm install
```

### Run the Frontend

Start the React development server:

```bash
npm run dev
```

The terminal will provide a local URL, usually:

```text
http://localhost:5173
```

---

## 3. Backend Setup

Open a **new terminal** and navigate to the backend:

```bash
cd backend
```

### Create a Python Virtual Environment

Using Python 3.13:

```bash
py -3.13 -m venv .venv
```

### Activate the Virtual Environment

#### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

#### Windows Command Prompt

```cmd
.venv\Scripts\activate
```

After activation, your terminal should show:

```text
(.venv)
```

### Install Python Dependencies

With the virtual environment activated:

```bash
python -m pip install -r requirements.txt
```

Run this again after pulling new code, because dependencies are added over
time. The transaction import added two: `openpyxl` (reads Excel files) and
`python-multipart` (lets FastAPI accept file uploads). If the backend fails to
start with an error mentioning `python-multipart`, or a module is "not found",
this is the fix.

---

## 4. Environment Variables

The backend connects to NeonDB using a `DATABASE_URL` environment variable.
This value is a **secret** and is never stored in the repository, so every
developer creates their own `.env` file locally.

### Step 1 — Get the connection string from Neon

Open the project's connection dialog (you must be signed in to Neon and be a
member of the project):

**[Open the Neon connect dialog](https://console.neon.tech/app/projects/lively-breeze-57809383/branches/br-wild-glitter-b5o0demq?database=neondb&modal=connect_branch)**

In the dialog:

1. Set **Database** to `neondb`.
2. Set **Role** to `neondb_owner`.
3. Leave **Connection pooling** enabled — the host should contain `-pooler`.
4. Click the copy icon to copy the full connection string.

You can also reach this dialog manually: Neon Console → project **Moneysmart**
→ branch **production** → **Connect**.

The copied string looks like this:

```text
postgresql://neondb_owner:PASSWORD@ep-xxxx-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require
```

> If the password shows as `********`, click **Show password** first, or use
> **Reset password** to generate a new one. Resetting invalidates the old
> password for everyone, so tell the team before you do it.

### Step 2 — Create your `.env` file

Create a file named `.env` inside the `backend` directory:

```text
backend/
├── .env            <-- you create this (never committed)
├── .env.example    <-- template, safe to commit
└── ...
```

The quickest way is to copy the template:

#### Windows PowerShell

```powershell
cd backend
Copy-Item .env.example .env
```

#### macOS / Linux

```bash
cd backend
cp .env.example .env
```

### Step 3 — Paste in your connection string

Open `backend/.env` and replace the placeholder so the file contains a single
line with the string you copied from Neon:

```env
DATABASE_URL=postgresql://neondb_owner:PASSWORD@ep-xxxx-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require
```

Rules to avoid the common mistakes:

* **No quotes** around the value and **no spaces** around the `=`.
* Keep it on **one line**, including the `?sslmode=require&channel_binding=require` part.
* Keep the `-pooler` host — the pooled endpoint handles many short connections better.

### Step 3b — Add a JWT secret

Login tokens are signed with `JWT_SECRET`. Generate one:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

and put it in `backend/.env` on its own line:

```env
JWT_SECRET=paste-the-generated-value-here
```

The backend refuses to start without it, or if it is shorter than 32
characters. Each developer can use their own value locally. The deployed
backend needs its own secret, set in the host's environment settings.

### Step 4 — Verify it works

Start the backend (see section 5) and open:

```text
http://127.0.0.1:8000/health/db
```

A `200` response showing the PostgreSQL version means you are connected:

```json
{ "status": "ok", "version": "PostgreSQL 18.6 ..." }
```

A `503` means the backend could not reach the database. Check that `.env` is in
the `backend` folder (not the project root), that the line starts with
`DATABASE_URL=`, and that the password was pasted in full.

### Working on your own data (recommended)

By default everyone shares the `production` branch, so you are all reading and
writing the same rows. To get an isolated copy of the database, create your own
Neon branch: Neon Console → **Branches** → **New branch**, parent `production`.
Then use that branch's connection string in your `.env`. Branches are instant
and included in the free plan.

### Important

**Never commit your `.env` file to GitHub.**

`.gitignore` is configured to keep `.env` out of the repository. Committing a
credential means it stays in the git history even after deletion, and the
password then has to be rotated in Neon. Keeping the repository private is not a
substitute for this.

---

## 5. Run the Backend

Make sure your virtual environment is activated and you are inside the `backend` directory.

Run:

```bash
uvicorn app.main:app --reload
```

The backend will normally run at:

```text
http://127.0.0.1:8000
```

FastAPI's interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

The database health check is at:

```text
http://127.0.0.1:8000/health/db
```

See [Step 4](#step-4--verify-it-works) above for how to read its response.

---

# Running the Full Application

You will generally need **two terminals** running at the same time.

### Terminal 1 — Backend

```bash
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

### Terminal 2 — Frontend

```bash
cd frontend
npm run dev
```

The React frontend communicates with the FastAPI backend, which communicates with NeonDB.

In development the frontend calls `/api/...`, and the Vite dev server forwards
those requests to the backend at `http://127.0.0.1:8000` (see
`frontend/vite.config.js`), so no CORS setup is needed. Start the backend first,
or the frontend's **System status** panel will show it as unreachable.

The frontend has sign-in and sign-up pages, then a sidebar with Dashboard,
Transactions, Budgets, Saving goals, reports, and Settings. Settings is where you change
your display name. A side panel shows API/database health and a log of recent
API calls; it is off by default.

---

# Authentication

Email + password, with a signed token (JWT):

1. `POST /auth/register` or `POST /auth/login` returns `{ access_token, token_type, user }`.
   Passwords are stored only as bcrypt hashes.
2. The frontend sends the token on every request: `Authorization: Bearer <token>`.
3. The backend reads the user from the token. Every budgets, goals and
   transactions route only reads or changes **that user's** rows; another
   user's id returns 404. No route takes a `user_id` from the request.
4. Tokens expire after `JWT_EXPIRE_MINUTES` (default 60). Logging out means the
   frontend discards its token; the server keeps no session.

**Demo accounts**, password `Password123!`: `alex.demo@example.com` (the full
demo) and `priya.demo@example.com` (a second user, to show data never leaks
between accounts). To put their data back to a known state before a demo, see
**[the demo runbook](docs/demo-runbook.md)**:

```bash
cd backend
export DEMO_DATABASE_URL="postgresql://...dev-branch.../neondb?sslmode=require"
python scripts/reset_demo.py
```

It only ever touches those two accounts, and it refuses to run against the
database in your `backend/.env`.

**Trying the API in `/docs`:** call `POST /auth/login`, copy `access_token`,
click **Authorize** (top right), and paste it in.

**Shared database created before login existed?** Its demo users still have
placeholder passwords. Run this once in the Neon SQL editor (tell the team
first) so the demo accounts can sign in:

```sql
UPDATE users
SET password_hash = '$2b$12$.4eE9MQZerS7eYKmifvE8eyr9/yN9Vj14216LsyWCL4LNf1TLkemC'
WHERE email IN ('alex.demo@example.com', 'priya.demo@example.com');
```

---

# Scripts

Two helper scripts live in `backend/scripts`. Both are run from the `backend`
folder with the virtual environment activated.

| Script | What it does |
|--------|--------------|
| `python scripts/reset_demo.py` | Puts the two demo accounts back to a known state, dated around today so the dashboard, budget warnings and spending summary all have something to show. Needs `DEMO_DATABASE_URL`; refuses to touch the database in your `.env`. |
| `python scripts/click_through.py [URL]` | Walks the whole app against a running backend — sign up, import, transaction, budget, warning, goal, summary, two-user safety — and prints PASS or FAIL per step. Defaults to `http://127.0.0.1:8000`. Exits non-zero if anything failed, so it doubles as a smoke test after a deploy. |

Full instructions, plus the by-hand browser checklist, are in
[the demo runbook](docs/demo-runbook.md).

---

# Running the Tests

The backend tests (`backend/tests`) create accounts and write data, so they run
against a **local** Postgres database, never Neon. `tests/conftest.py` refuses
to start unless the database host is `localhost`.

1. Install PostgreSQL locally (the official installer includes `psql` and
   pgAdmin; on macOS, `brew install postgresql`).
2. Create the test database and load the schema and demo data, from the
   repository root:

   ```bash
   createdb moneysmart_test
   psql -d moneysmart_test -f docs/database/schema.sql
   psql -d moneysmart_test -f docs/database/seed-data.sql
   ```

   On macOS with Homebrew, install and start it first, and put `psql` on your
   PATH (the versioned formula is keg-only):

   ```bash
   brew install postgresql@16
   brew services start postgresql@16
   export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
   ```

   On Windows, add `-U postgres` to each command. You can also run the two
   files in pgAdmin's Query Tool instead. `schema.sql` starts from scratch, so
   rerun both files whenever the schema changes.

   `seed-data.sql` dates its rows from the day you load it rather than from
   fixed days, so the dashboard, the budget warnings and the spending summary
   always have a current month to show. Reload it if the sample data ever
   starts looking stale.
3. With the virtual environment activated:

   ```bash
   cd backend
   pytest
   ```

By default the tests connect to
`postgresql://postgres:postgres@localhost:5432/moneysmart_test`. If your local
user, password or port differ (Homebrew, for example, uses your Mac username
with no password), set `TEST_DATABASE_URL` first:

```powershell
$env:TEST_DATABASE_URL = "postgresql://USER:PASSWORD@localhost:5432/moneysmart_test"   # Windows
```

```bash
export TEST_DATABASE_URL="postgresql://USER@localhost:5432/moneysmart_test"            # macOS / Linux
```

The tests sign tokens with their own `JWT_SECRET` and never read your
`backend/.env` database, so they cannot reach Neon by accident.

Passing looks like `NN passed` with no `failed` or `error` lines. To run only
some tests:

```bash
pytest tests/test_import.py        # one file
pytest -k "duplicate"              # tests whose name contains "duplicate"
pytest -x                          # stop at the first failure
```

What each file covers:

| File | Covers |
| --- | --- |
| `test_auth.py` | sign up, log in, wrong password, expired token, protected routes, one user can't touch another's data |
| `test_transactions.py` | create, list with filters, view, edit, delete, goal links, own data only |
| `test_import.py` | CSV and Excel import: good files, bad rows, wrong columns, duplicates, goal names, the sample files in `docs/import-samples/` |
| `test_warnings_and_summary.py` | the 80% and 100% boundaries, the summary when the database is down, and a user with no data ([results](docs/test-results-ms-040.md)) |
| `test_two_users.py` | one account cannot read or change another's budgets, goals or transactions |
| `test_export.py`, `test_budget_warnings.py`, `test_budgets.py`, `test_categories.py`, `test_config.py`, `test_spending_summary.py`, `test_spending_estimate.py` | export, budget warnings and statuses, category cleaning, settings, summary and estimate wording |

# Demo Walkthrough

1. Start the backend and frontend.
2. Sign in as alex.demo@example.com using Password123!
3. Show the Dashboard: income, spending, budgets, goals, charts, warnings, and summary.
4. Open Transactions and add an expense.
5. Show that the matching budget/dashboard updates.
6. Open Saving Goals and show contribution progress.
7. Open Reports, choose a date range, and download the CSV.
8. Open Settings and show the logged-in account.
9. Sign out and sign in as priya.demo@example.com.
10. Show that Priya sees only her own data.