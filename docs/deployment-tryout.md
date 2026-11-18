# Putting the app online (MS-039 try-out, MS-047 live)

MoneySmart runs online as two free services on [Render](https://render.com),
using our Neon database. The same setup serves the try-out (MS-039) and the
real launch (MS-047); going live adds the checklist in
[Going live](#going-live-ms-047).

| Part | Render service | Address |
|------|----------------|---------|
| Backend (FastAPI) | `moneysmart-api` (web service) | `https://moneysmart-api.onrender.com` |
| Frontend (React) | `moneysmart-web` (static site) | `https://moneysmart-web.onrender.com` |

**Live since 2026-11-18** at those two addresses, from the Blueprint, with both
names as planned. The check is recorded under
[Go-live check](#go-live-check-2026-11-18).

Both are described in [`render.yaml`](../render.yaml) at the top of the repo, so
Render can create them in one go. If one of those names is already taken on
Render, it adds a few random characters; use the addresses Render shows you.

How the pieces talk:

```text
browser ──> moneysmart-web   (the built React files)
   │
   └──────> moneysmart-api   (VITE_API_URL)  ──> Neon (DATABASE_URL)
```

Locally the Vite dev server forwards `/api` to the backend, so everything looks
like one website. Online they are two websites, so:

* the frontend is built with `VITE_API_URL` set to the backend's address, and
* the backend is told, with `CORS_ORIGINS`, that the frontend's address is
  allowed to call it. Without this the browser blocks every request.

---

## What you need

* A Render account. Sign up with GitHub so Render can see the repository.
* Access to the Neon project, to copy the connection string (README, section 4).
* `render.yaml` on the branch you deploy, so merge this work into `main` first.

---

## Going live (MS-047)

Finished when anyone with the link can use the app. Do these in order; the
team agreed nothing goes live without automatic checks (MS-089) and a safe way
to change the live database (MS-090).

1. **The GitHub checks (MS-089) are merged** and green on `main`.
2. **The live database has every change.** From `backend/`, with the usual
   `backend/.env` (see [`docs/database/changes/README.md`](database/changes/README.md)):

   ```bash
   python scripts/apply_db_changes.py            # lists what's "not yet"
   python scripts/apply_db_changes.py --apply    # runs those
   python scripts/apply_db_changes.py            # "Nothing to apply"
   ```

   The first time, this only creates the `schema_changes` table. Never run
   `schema.sql` on Neon: it starts by dropping every table.
3. **Create the two services** with [Steps](#steps) 1 and 2 below, if they
   don't exist yet.
4. **Deploy only what passes the checks.** In `render.yaml`, change
   `autoDeployTrigger: commit` to `autoDeployTrigger: checksPass` for both
   services and merge that (or, in Render: each service → Settings →
   Auto-Deploy → *After CI checks pass*). Not before step 1: Render never
   auto-deploys a commit that has no checks.
5. **Check it as a stranger would.** Do [Step 3](#3-check-it-works) below, then,
   in a private browser window, sign up with a new email, add a transaction
   and export it. That is the "anyone with the link" test.
6. **Walk the whole app once** against the live backend; every step should
   say PASS:

   ```bash
   python scripts/click_through.py https://moneysmart-api.onrender.com
   ```

   It leaves one throwaway `clickthrough-...@example.com` account behind,
   which is fine (see `docs/demo-runbook.md`).
7. **Write the address down** in the README and the schedule, and close
   MS-039 and MS-047.

From then on, a change to the database is a new numbered file in
`docs/database/changes/`, applied with step 2 **before** the code that needs
it is deployed.

---

## Steps

### 1. Create both services from the Blueprint

1. Render Dashboard → **New** → **Blueprint**.
2. Pick the `ygtdalkilic/MoneySmart` repository and the `main` branch.
3. Render reads `render.yaml` and lists `moneysmart-api` and `moneysmart-web`.
   It asks for the values marked `sync: false`:

   | Key | Service | Value |
   |-----|---------|-------|
   | `DATABASE_URL` | moneysmart-api | The Neon connection string, exactly as in your `backend/.env` (the `-pooler` one, one line, no quotes) |
   | `CORS_ORIGINS` | moneysmart-api | `https://moneysmart-web.onrender.com` |
   | `VITE_API_URL` | moneysmart-web | `https://moneysmart-api.onrender.com` |

   `JWT_SECRET` is not asked for: Render generates a random one.
4. Click **Apply**. The first build takes a few minutes.

### 2. Fix the addresses if Render changed the names

Open each service in the dashboard and look at the address under its name.

* If the **frontend's** address is different, put it in `CORS_ORIGINS` on
  `moneysmart-api` (Environment tab). Saving restarts the backend.
* If the **backend's** address is different, put it in `VITE_API_URL` on
  `moneysmart-web`, then **Manual Deploy → Deploy latest commit**. The address
  is baked into the files when the site is built, so changing it does nothing
  until the next build.

### 3. Check it works

1. Open `https://moneysmart-api.onrender.com/health/db`. It should show
   `{"status": "ok", "version": "PostgreSQL ..."}`. The first visit can take
   up to a minute (see "Free plan sleep" below).
2. Open `https://moneysmart-web.onrender.com` and sign in with the demo
   account `alex.demo@example.com` / `Password123!`.
3. The **System status** panel should show **API** and **Database** in green.
4. Open **Transactions**, then **Export CSV**: a `.csv` file downloads.
5. Reload the page while on `/transactions`: it should come back, not show a
   "Not Found" page.

When all five work, MS-039 is done. Write the address and the date in the
schedule's comment for MS-039.

---

## Things to know

* **Free plan sleep.** The backend goes to sleep after 15 minutes with no
  visits. The next request wakes it, which takes about a minute; the app shows
  "Backend unreachable" if it gives up first. Click **Recheck** in the status
  panel. Before a demo, open `/health/db` a minute early.
* **It is our real database.** The app uses the same Neon data as everyone's
  `.env`. Anyone with the link can sign up: before going live, don't share it
  outside the team; after going live, that's the point.
* **No secrets in the repo.** `DATABASE_URL` and `JWT_SECRET` live only in
  Render's Environment tab. Never put them in `render.yaml`.
* **Changing `JWT_SECRET` signs everyone out**, because old login tokens no
  longer check out.
* **New commits on `main` redeploy both services** automatically, or, after
  step 4 of [Going live](#going-live-ms-047), only once their checks pass.
* **Security headers.** The site tells browsers not to show it inside other
  sites' frames, not to guess file types, and not to send its page addresses
  to other sites (`headers` in `render.yaml`).
* **Who can open the Render dashboard.** Only the workspace owner (Yigit):
  inviting team members needs Render's paid Professional plan. Nobody needs
  the dashboard to deploy, because merging to `main` deploys. For logs,
  environment variables or a manual redeploy, ask Yigit.

---

## When something goes wrong

| What you see | Likely cause | Fix |
|--------------|--------------|-----|
| Build fails: Python version not available | Render doesn't have `3.13.15` yet | Change `PYTHON_VERSION` in `render.yaml` to a 3.13 version Render lists |
| Backend crashes on start: `database_url` / `jwt_secret` "Field required" | An environment variable is missing | Add it in the backend's Environment tab |
| Backend crashes on start: `cors_origins` "is not a website address" | `CORS_ORIGINS` has a `*`, a path, or no `https://` (refused on purpose, MS-063) | Use the site's exact address, e.g. `https://moneysmart-web.onrender.com` |
| `/health/db` answers `503` | Wrong or incomplete `DATABASE_URL` | Paste the Neon string again, in full, on one line |
| Site loads, but status panel says "Backend unreachable" while `/health/db` works in the browser | `CORS_ORIGINS` doesn't match the site's address exactly | Use the site's address with `https://` and no path, e.g. `https://moneysmart-web.onrender.com` |
| Signing in fails with odd errors, and the browser's Network tab shows requests to `moneysmart-web.onrender.com/api/...` | `VITE_API_URL` was empty when the site was built, so it called itself | Set it, then redeploy the site |
| Reloading `/budgets` shows "Not Found" | The rewrite rule is missing | Check **Redirects/Rewrites** on the site: `/*` → `/index.html`, Rewrite |

---

## Go-live check (2026-11-18)

How each step of [Going live](#going-live-ms-047) went:

| Step | Result |
|------|--------|
| 1. GitHub checks (MS-089) | **Not merged yet.** The app went live without them, so `autoDeployTrigger` stays `commit`. Do step 4 once the checks are on `main` |
| 2. Live database has every change | Done: `001` on 2026-11-09, `002` and `003` on 2026-11-18. 002 squared off 1 budget and copied none aside; users and transactions untouched |
| 3. Both services | Created from the Blueprint, both names as planned |
| 5. Check it works | `/health/db` answers `ok`. The site is built with the API's address. Demo sign-in works. Reloading `/budgets` gives the app, not "Not Found" |
| 6. Click-through against the live API | **22 of 22 steps passed** (sign-up, import, transactions, budget warning, goal, bill paid, summary, export, two-user safety) |
| Safety (MS-063) | CORS lets the site in (`access-control-allow-origin: https://moneysmart-web.onrender.com`) and refuses another origin (400, no allow header). The three security headers are on every page |

## Problems found while going live

* **The manifest was served as `binary/octet-stream`.** Browsers accept it,
  but the right type is `application/manifest+json`; set with a header in
  `render.yaml`.
* **Render team invites need a paid plan.** See "Who can open the Render
  dashboard" above.
