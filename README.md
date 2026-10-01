# MoneySmart

A full-stack budgeting and finance tracking application built with **React**, **Python/FastAPI**, and **NeonDB (PostgreSQL)**.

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
git clone https://github.com/hnguyen169/MoneySmart.git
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

The current frontend is a placeholder for exercising the backend: it shows
API/database health, lets you pick a seed user, and manage budgets (spent and
remaining come from the `budget_progress` view, with an alert once spending
passes the budget's warning threshold), saving goals, and transactions (filter
by type, category and date; expenses can be put toward one of the user's saving
goals). It also has a log of recent API calls.