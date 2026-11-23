# Demo day checklist (MS-080)

What to do before, during and after the final demonstration, in order. Tick
each box as you go. The demo itself (accounts, what to click, what each screen
should show) is in **[the demo runbook](demo-runbook.md)**; this page does not
repeat it.

Commands are run from the `backend` folder with the virtual environment
activated, unless a step says otherwise. They are written for macOS / Linux;
on Windows PowerShell use `$env:NAME = "value"` instead of `export NAME="value"`.

---

## Decide first: which database the demo uses

The reset script only resets the database you point it at, so the app you
show must use **that same database**.

* **Plan A, the usual one:** the app runs on the demo laptop against the Neon
  **Dev** branch. `reset_demo.py` resets Dev. Nothing on `production` is
  touched.
* **Plan B, only if the app is online by then:** the online app uses Neon
  `production`. `reset_demo.py` refuses to run on the database in your
  `backend/.env` on purpose, so the team must agree beforehand how the demo
  accounts on the live site get their data. If that is not agreed, use Plan A.

Write the choice here: ______________________

---

## The day before

**Code**

- [ ] Get the latest code:

  ```bash
  git switch main
  git pull
  ```

- [ ] Install anything new (both are safe to rerun):

  ```bash
  cd backend
  python -m pip install -r requirements.txt
  cd ../frontend
  npm install
  ```

**Database**

- [ ] **Apply any new database change files on Neon `production`.** One person
  does this, and says so in the team chat first. It uses the `DATABASE_URL` in
  `backend/.env` ([details](database/changes/README.md)):

  ```bash
  python scripts/apply_db_changes.py            # 1. look: "applied" or "not yet"
  python scripts/apply_db_changes.py --apply    # 2. run the "not yet" ones
  python scripts/apply_db_changes.py            # 3. check: "Nothing to apply"
  ```

  Never run `schema.sql` on Neon; it starts by dropping every table.

- [ ] **Apply them on the Dev branch too**, so the demo database has every
  table the code needs (bills, for example, came in change 003). Point
  `DATABASE_URL` at Dev for these commands only (Neon Console → Branches →
  Dev → Connect):

  ```bash
  export DATABASE_URL="postgresql://...dev-branch.../neondb?sslmode=require"
  python scripts/apply_db_changes.py --apply
  python scripts/apply_db_changes.py            # "Nothing to apply"
  unset DATABASE_URL
  ```

- [ ] **Reset the demo accounts** on Dev, and read the table it prints:

  ```bash
  export DEMO_DATABASE_URL="postgresql://...dev-branch.../neondb?sslmode=require"
  python scripts/reset_demo.py
  ```

  Expect Transport **EXCEEDED**, Dining **WARNING**, Groceries and
  Entertainment **OK**, and "Wrote 36 transactions, 5 budgets, 5 saving
  goals, 4 bills." The data is dated around today, so run it again on the
  morning of the demo if the demo is in a new month.

**Tests**

- [ ] Backend tests, on your **local** database (never Neon; see README,
  "Running the Tests"):

  ```bash
  pytest
  ```

  Expect `NNN passed` and no `failed` or `error`.

- [ ] Frontend builds and its tests pass:

  ```bash
  cd ../frontend
  npm run build
  npx vitest run
  ```

**The app**

- [ ] **Online (Plan B only):** open
  `https://moneysmart-api.onrender.com/health/db` and
  `https://moneysmart-web.onrender.com`, then walk the whole app:

  ```bash
  python scripts/click_through.py https://moneysmart-api.onrender.com
  ```

  Every step should say PASS. It leaves one throwaway
  `clickthrough-...@example.com` account behind.

- [ ] **Local (Plan A, and the fallback for Plan B):** rehearse the full demo
  on the demo laptop. Terminal 1, backend against Dev:

  ```bash
  cd backend
  export DATABASE_URL="postgresql://...dev-branch.../neondb?sslmode=require"
  uvicorn app.main:app
  ```

  A `DATABASE_URL` set in the terminal wins over the one in `backend/.env`,
  so `.env` does not need editing. Terminal 2, frontend:

  ```bash
  cd frontend
  npm run dev
  ```

  Open `http://localhost:5173`. The frontend expects the backend on port
  8000, so leave it on the default port.

- [ ] Run the click-through against the local backend; expect "22 of 22 steps
  passed":

  ```bash
  python scripts/click_through.py
  ```

- [ ] Go through the by-hand table in the [runbook](demo-runbook.md#by-hand-in-the-browser)
  once, in the browser you will demo in.

**Kit**

- [ ] Record a **backup video** of the whole demo (screen recording of the
  rehearsal above). Keep a copy on the laptop *and* on a USB stick or shared
  drive.
- [ ] Slides saved locally as `.pptx` **and** `.pdf`, in case the room's
  computer has no PowerPoint or there is no internet.
- [ ] Laptop charged; charger, HDMI / USB-C adapter packed.
- [ ] Agree who does what (fill in):

  | Role | Who |
  |------|-----|
  | Talks through the slides | |
  | Clicks during the demo | |
  | Talks during the demo | |
  | Watches the time, runs the fallback if needed | |

---

## 30 minutes before

- [ ] Laptop plugged in, on the room's Wi-Fi, connected to the projector.
- [ ] **Start the servers** (Plan A): the two terminals above. Or, Plan B,
  **wake the online backend**: open its `/health/db`. The free Render tier
  sleeps after 15 minutes and takes about a minute to wake.
- [ ] **Health check:** `http://127.0.0.1:8000/health/db` (or the online one)
  shows `"status": "ok"`. A `503` means no database: check the
  `DATABASE_URL` in that terminal.
- [ ] Quick smoke test: `python scripts/click_through.py` (add the online
  address for Plan B). Expect every step to pass.
- [ ] **Sign in as Alex** (`alex.demo@example.com`, `Password123!`) and open
  the dashboard so the first screen is ready. Sign in as **Priya** in a
  private window and leave it there for the "data stays private" moment.
  * Type the password carefully: **5 wrong tries lock that email for 15
    minutes**.
  * A sign-in lasts **60 minutes**, so sign in within the hour before the
    demo, not the evening before.
- [ ] Browser: zoom to 110–125% so the back row can read it, close every other
  tab, hide the bookmarks bar, full screen. Turn on Do Not Disturb so no
  notifications pop up.
- [ ] Light or dark: **Settings**, the Light / Dark button. **Light** usually
  reads better on a projector; check on the real screen and pick one. The
  browser remembers the choice.
- [ ] Have the import files ready to pick:
  `docs/import-samples/demo-good.csv` and
  `docs/import-samples/demo-with-mistakes.csv`.
- [ ] Backup video and the slide PDF open in the background.

---

## During the demo

- Follow **[the demo runbook](demo-runbook.md)** for the accounts, the order
  of screens and what each one should show. For a three-minute route through the
  newest screens, see [the rework notes](rework-daily-driver.md#a-3-minute-demo-route-through-the-new-parts).
- The clicker says what they are about to click, then clicks.
- If a screen takes more than about 10 seconds, say so, move on to the next
  step, and come back if there is time.
- Do not import `big-1200-rows.csv` live; it works, but it is not worth the
  wait in front of an audience.

---

## If something breaks

| What you see | Do this |
|--------------|---------|
| First online page is very slow | The backend is waking up (about a minute). Keep talking; it will answer. |
| "Database unreachable" or a `503` | Open `/health/db` to confirm, then switch to the local copy (Plan A). |
| The demo data looks wrong or empty | `python scripts/reset_demo.py` (takes seconds), then reload the page. |
| Sign-in says too many attempts (`429`) | Sign in as Priya instead, or wait 15 minutes. Locally, restarting the backend also clears it (the count is kept in memory). |
| Suddenly signed out | The 60-minute sign-in ran out. Sign in again. |
| Frontend says the backend is unreachable | The backend terminal is not running, or not on port 8000. Restart it. |
| The laptop or projector fails | Play the backup video, or move to a teammate's laptop that was set up the same way. |
| Nothing works | Backup video plus the slides. Explain what the audience would have seen. |

---

## After the demo

- [ ] Stop both servers (Ctrl+C in each terminal).
- [ ] Write down anything that went wrong, and any question the professor
  asked that we could not answer well. Open an issue for each real bug.
- [ ] Optional: run `reset_demo.py` again so Dev is clean for the next person.
- [ ] Note the result in the weekly log.
