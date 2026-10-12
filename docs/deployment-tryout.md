# Online try-out (MS-039)

A small online copy of MoneySmart, so hosting problems show up now instead of
in week 7. It runs as two free services on [Render](https://render.com), using
our Neon database:

| Part | Render service | Address |
|------|----------------|---------|
| Backend (FastAPI) | `moneysmart-api` (web service) | `https://moneysmart-api.onrender.com` |
| Frontend (React) | `moneysmart-web` (static site) | `https://moneysmart-web.onrender.com` |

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
* **It is our real database.** The try-out uses the same Neon data as everyone's
  `.env`. Anyone with the link can sign up, so don't share it outside the team.
* **No secrets in the repo.** `DATABASE_URL` and `JWT_SECRET` live only in
  Render's Environment tab. Never put them in `render.yaml`.
* **Changing `JWT_SECRET` signs everyone out**, because old login tokens no
  longer check out.
* **New commits on `main` redeploy both services** automatically.

---

## When something goes wrong

| What you see | Likely cause | Fix |
|--------------|--------------|-----|
| Build fails: Python version not available | Render doesn't have `3.13.15` yet | Change `PYTHON_VERSION` in `render.yaml` to a 3.13 version Render lists |
| Backend crashes on start: `database_url` / `jwt_secret` "Field required" | An environment variable is missing | Add it in the backend's Environment tab |
| `/health/db` answers `503` | Wrong or incomplete `DATABASE_URL` | Paste the Neon string again, in full, on one line |
| Site loads, but status panel says "Backend unreachable" while `/health/db` works in the browser | `CORS_ORIGINS` doesn't match the site's address exactly | Use the site's address with `https://` and no path, e.g. `https://moneysmart-web.onrender.com` |
| Signing in fails with odd errors, and the browser's Network tab shows requests to `moneysmart-web.onrender.com/api/...` | `VITE_API_URL` was empty when the site was built, so it called itself | Set it, then redeploy the site |
| Reloading `/budgets` shows "Not Found" | The rewrite rule is missing | Check **Redirects/Rewrites** on the site: `/*` → `/index.html`, Rewrite |

---

## Problems found during the try-out

Write down anything that went wrong and how it was fixed, so week 7 (MS-047,
putting the app online for real) can avoid it.

* _(none yet)_
