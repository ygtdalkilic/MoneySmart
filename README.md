# MoneySmart

A budgeting app: transactions, budgets, bills, saving goals, reports and alerts.
Built with **React** (`frontend/`), **Python/FastAPI** (`backend/`) and **Neon
Postgres**.

## Try it online

**https://moneysmart-web.onrender.com**: sign up with any email, or sign in
with the demo account `alex.demo@example.com` / `Password123!`.

| Part | Address |
|------|---------|
| App | https://moneysmart-web.onrender.com |
| API | https://moneysmart-api.onrender.com (health check: [`/health/db`](https://moneysmart-api.onrender.com/health/db)) |

* Render's free plan puts the API to sleep after 15 minutes without visits. The
  first visit after that takes about a minute; before a demo, open `/health/db`
  a minute early.
* Every merge to `main` goes live by itself within a few minutes. Setup and
  troubleshooting: [`docs/deployment-tryout.md`](docs/deployment-tryout.md).

---

## Where things are

| Path | What |
|------|------|
| `frontend/` | React 19 + Vite. `src/api.js` is the one fetch wrapper; `src/pages/` has one file per screen |
| `backend/app/` | FastAPI, one router file per feature, raw SQL with named parameters |
| `backend/tests/` | pytest, runs against a **local** Postgres only |
| `backend/scripts/` | demo reset, click-through, database change runner (see [Scripts](#scripts)) |
| `docs/database/` | `schema.sql` (local copies), `seed-data.sql`, numbered `changes/` for Neon |
| `docs/` | [API examples](docs/api-examples.md), [demo runbook](docs/demo-runbook.md), [demo day checklist](docs/demo-day-checklist.md), test write-ups (`test-results-*.md`) |
| `render.yaml` | the two Render services |

---

## Setup

You need **Git**, **Node.js** with npm, **Python 3.13**, and access to the
team's **Neon** project.

```bash
git clone https://github.com/ygtdalkilic/MoneySmart.git
cd MoneySmart
```

### Frontend

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

In development the frontend calls `/api/...` and the Vite dev server forwards
it to the backend on `127.0.0.1:8000` (`frontend/vite.config.js`), so no CORS
setup is needed. Start the backend first.

### Backend

In a second terminal:

```bash
cd backend
python3.13 -m venv .venv                     # Windows: py -3.13 -m venv .venv
source .venv/bin/activate                    # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt    # rerun after pulling: dependencies change
```

### Environment variables

The backend reads `backend/.env`, which is **never committed**. Copy the
template and fill in two values:

```bash
cp .env.example .env                         # Windows: Copy-Item .env.example .env
```

1. **`DATABASE_URL`**: the Neon connection string. Open the
   [Neon connect dialog](https://console.neon.tech/app/projects/lively-breeze-57809383/branches/br-wild-glitter-b5o0demq?database=neondb&modal=connect_branch)
   (Neon Console → project **Moneysmart** → branch **production** → **Connect**),
   choose database `neondb`, role `neondb_owner`, keep **Connection pooling** on
   (the host contains `-pooler`), and copy the string. If the password shows as
   `********`, click **Show password**. Do not use **Reset password** without
   telling the team: it breaks everyone's `.env`.
2. **`JWT_SECRET`**: at least 32 characters, used to sign login tokens. Make one:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

Each line is `NAME=value`: no quotes, no spaces around `=`, one line.

> Never commit `.env`. A password in git history stays there after deletion and
> has to be rotated in Neon. A private repository is not a substitute.

By default everyone shares the `production` branch, so you all read and write the
same rows. For your own copy, create a Neon branch (Neon Console → **Branches** →
**New branch**, parent `production`) and use its connection string instead.

### Run the backend

```bash
uvicorn app.main:app --reload
```

* API: `http://127.0.0.1:8000`, interactive docs at `/docs`.
* `http://127.0.0.1:8000/health/db` should answer `{"status": "ok", "version": "PostgreSQL ..."}`.
  A `503` means the database is unreachable: check that `.env` is in `backend/`
  (not the repository root), that the line starts with `DATABASE_URL=`, and that
  the password was pasted in full.

---

## Authentication

Email and password, with a signed token (JWT).

* `POST /auth/register` or `POST /auth/login` returns `{ access_token, token_type, user }`.
  Passwords are stored only as bcrypt hashes.
* The frontend sends `Authorization: Bearer <token>` on every request. Tokens
  expire after `JWT_EXPIRE_MINUTES` (default 60); signing out means the browser
  discards its token, and the server keeps no session.
* Every route reads the user from the token and only touches **that user's**
  rows; another user's id is a 404. No route takes a `user_id` from the request.

To try the API in `/docs`: call `POST /auth/login`, copy `access_token`, click
**Authorize**, paste it in.

**Demo accounts**, password `Password123!`: `alex.demo@example.com` (the full demo)
and `priya.demo@example.com` (a second user, to show data never leaks between
accounts). How to put their data back before a demo is in the
[demo runbook](docs/demo-runbook.md).

---

## Scripts

Run from `backend/` with the virtual environment active.

| Script | What it does |
|--------|--------------|
| `python scripts/reset_demo.py` | Puts the two demo accounts back to a known state, dated around today. Needs `DEMO_DATABASE_URL` and refuses to touch the database in your `.env`. |
| `python scripts/click_through.py [URL]` | Walks the whole app against a running backend and prints PASS or FAIL per step. Defaults to `http://127.0.0.1:8000`. Exits non-zero on any failure, so it doubles as a smoke test after a deploy. |
| `python scripts/apply_db_changes.py [--apply]` | Lists, then runs, the numbered database change files. See [`docs/database/changes/README.md`](docs/database/changes/README.md). |

The other two scripts (`generate_load_test_csv.py`, `make_big_import.py`) build
the large import files used in the load tests.

---

## Running the tests

The backend tests create accounts and write data, so they run against a **local**
Postgres, never Neon. `tests/conftest.py` refuses to start unless the host is
`localhost`.

1. Install and start PostgreSQL (macOS: `brew install postgresql@16 && brew services start postgresql@16`,
   then `export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"`). On Windows use
   the official installer and add `-U postgres` to each command below.
2. From the repository root, create the test database and load the schema and
   demo data. `schema.sql` starts by dropping everything, so rerun both files
   whenever the schema changes:

   ```bash
   createdb moneysmart_test
   psql -d moneysmart_test -f docs/database/schema.sql
   psql -d moneysmart_test -f docs/database/seed-data.sql
   ```

3. With the virtual environment active:

   ```bash
   cd backend
   pytest
   ```

The default connection is `postgresql://postgres:postgres@localhost:5432/moneysmart_test`.
If yours differs (Homebrew uses your Mac username and no password), set
`TEST_DATABASE_URL` first, for example
`export TEST_DATABASE_URL="postgresql://USER@localhost:5432/moneysmart_test"`
(Windows: `$env:TEST_DATABASE_URL = "..."`). The tests sign tokens with their own
`JWT_SECRET` and never read your `.env`, so they cannot reach Neon by accident.

Passing looks like `NNN passed` with no `failed` or `error` lines. Useful options:
`pytest tests/test_import.py` (one file), `pytest -k duplicate` (by name),
`pytest -x` (stop at the first failure). One file per feature in `backend/tests/`;
the write-ups of the larger test passes are the `docs/test-results-*.md` files.

Frontend: `cd frontend && npm run lint && npx vitest run && npm run build`.

---

## Demo

Accounts, reset, the click-through and the by-hand checks are in the
[demo runbook](docs/demo-runbook.md); the day itself is in the
[demo day checklist](docs/demo-day-checklist.md); a three-minute route through
the newest screens is in [`docs/rework-daily-driver.md`](docs/rework-daily-driver.md).
