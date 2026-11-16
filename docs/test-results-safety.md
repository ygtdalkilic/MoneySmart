# MS-063 — Safety re-check

Before the app is online for anyone with the link, two questions had to have a
clear answer: **can one person reach another person's data**, and **is any
password or key on GitHub**. This is what was checked, how, and what was found.

Checked on `main` at `5aa48e2` (2026-11-08), and again at `8146fe4`
(2026-11-15) after the reports API (#138) and the week 9 hardening (#139)
were merged, plus the two guards added with
this write-up (sections 3 and 7).

---

## Results

| Check (from #69) | Result |
|------------------|--------|
| Every router takes `user: CurrentUser`; `test_every_route_needs_login.py` passes | pass |
| No route reads a `user_id` from the request | pass |
| `test_two_users.py` covers every feature | pass for every feature on `main`, including reports (test added here). Bills and alerts aren't merged yet; a new test fails until they are covered too |
| No real database string or `JWT_SECRET` anywhere in the git history | pass |
| `render.yaml` has no secret values | pass |
| Passwords hashed with bcrypt; login gives the same answer for a wrong email and a wrong password | pass |
| CORS allows only our site | pass, and now enforced by the backend's settings |

---

## 1. Every route needs a login

These are all the routes on `main`. Only the first four answer without a login.

| Area | Routes |
|------|--------|
| Public | `GET /`, `GET /health/db`, `POST /auth/register`, `POST /auth/login` |
| Account | `GET /auth/me`, `PATCH /auth/me` |
| Transactions | `GET`/`POST /transactions`, `GET /transactions/export`, `POST /transactions/import`, `GET`/`PATCH`/`DELETE /transactions/{id}` |
| Budgets | `GET`/`POST /budgets`, `GET /budgets/warnings`, `GET`/`PATCH`/`DELETE /budgets/{id}` |
| Saving goals | `GET`/`POST /saving-goals`, `GET`/`PATCH`/`DELETE /saving-goals/{id}` |
| Spending summary | `GET /spending-summary`, `GET /spending-summary/estimate` |
| Reports | `GET /reports` |

* Every protected route takes `user: CurrentUser`, which reads the user from
  the signed login token (`app/security.py`). A missing, made-up, expired or
  wrongly signed token is refused with 401, and so is a valid token for an
  account that no longer exists.
* Every query on a user's rows filters on `user_id = :user_id`, with the id
  from the token. Reads, edits and deletes use
  `WHERE id = :id AND user_id = :user_id`, so another person's id answers 404,
  the same as an id that doesn't exist.
* Putting a transaction toward a savings goal checks that the goal is the
  user's own. The database's foreign key only proves the goal exists. This is
  checked in the API and in the import (`test_another_users_goal_cannot_be_used`
  in `test_transactions.py` and `test_import.py`).
* `test_every_route_needs_login.py` reads the list of routes from the app
  itself, so it doesn't need updating when a route is added. When `bills.py`
  (MS-097), `reports.py` (MS-099) and `alerts.py` (MS-101) are merged, their
  routes are checked automatically.

## 2. No route reads a `user_id` from the request

* `test_no_route_lets_the_request_say_who_the_user_is` looks at every path,
  query, header, cookie and body field of every route: none is called
  `user_id`.
* `test_a_user_id_in_the_request_body_is_ignored` sends Priya's id in Alex's
  request anyway: the row is saved as Alex's.

## 3. Two users, every feature

`test_two_users.py` (MS-046) gives Priya one of everything and checks, from
Alex's side, the list, read, edit and delete of transactions, budgets and
saving goals, plus the budget warnings, the spending summary, the estimate,
the CSV export and `/auth/me`.

**New:** `test_every_feature_has_two_user_tests`. It lists the features the
app has (the first part of every route's path) and fails if one isn't in the
file's `COVERED` list. This turns "test_two_users.py covers bills, reports and
alerts" from something to remember into something the tests check.

It caught the first one straight away: the reports API (#138) was merged
without two-user tests. **New:** `test_alexs_report_counts_none_of_priyas_money`
asks for Alex's report by day, week and month while Priya has spending in the
same week: no categories, no trend rows, totals all 0. `app/reports.py` takes
`user: CurrentUser`, filters every query on `user_id`, and picks its only
SQL fragment (the grouping) from a fixed dictionary, so no request text
reaches the SQL. Bills and alerts will fail the test until theirs are added.

## 4. No passwords or keys on GitHub

Run over **every branch and every commit** (`git log --all -p`), not only the
current files:

| Search | Found |
|--------|-------|
| Committed `.env` files (`git ls-files`) | Only `backend/.env.example` |
| `postgresql://` | Only placeholders (`PASSWORD`, `password`, `ep-xxxx-pooler`, `...dev-branch...`) and `localhost` test databases |
| The real Neon password, host and `JWT_SECRET` from a local `backend/.env`, searched for as exact text | Not found, in the history or the current files |
| `jwt_secret` assignments | Only `change-me`, `change-me-with-your-own-secret`, `paste-the-generated-value-here`, the settings field, and the test-only value |
| Key formats: `sk-`, `sk-ant-`, `AKIA`, `ghp_`, `github_pat_`, `AIza`, `xox?-`, `rnd_`, `npg_`, private-key blocks | None (the only match is this list itself) |
| Any `api_key` / `secret` / `token` / `password` with a long quoted value | None |

The spending summary is worked out by our own SQL. It never called an outside
service, so there is no service key to look for. (The #69 comment asked for
one to be checked.)

`.gitignore` keeps `.env` and `.envrc` out. To repeat the main checks:

```bash
git ls-files | grep -i '\.env'
git log --all -p | grep -o -i -E 'postgres(ql)?://[^ "]*' | sort -u
git grep -n -i -E 'jwt_secret\s*[=:]'
```

## 5. `render.yaml`

The only literal values are the Python and Node versions and the three
security headers. `DATABASE_URL`, `CORS_ORIGINS` and `VITE_API_URL` are
`sync: false`, so Render asks for them and keeps them in its Environment tab.
`JWT_SECRET` is `generateValue: true`, so Render makes up a random one that
nobody has to copy anywhere.

## 6. Passwords and login

* Passwords are stored only as bcrypt hashes, each with its own random salt
  (`app/security.py`). A password over 72 bytes, which bcrypt would silently
  cut short, is refused at sign-up.
  (`test_the_password_is_never_stored_in_the_database`)
* A wrong password and an unknown email both answer 401
  `Incorrect email or password`. For an unknown email the backend still checks
  a dummy hash, so the answer takes as long as for a real account.
  (`test_login_with_an_unknown_email_gives_the_same_message`) Checked against a
  running backend too: both answers were exactly
  `{"detail":"Incorrect email or password"}`.
* **Repeated wrong passwords** (re-check of #139): the throttle added there
  counted per email *and* the first address in `X-Forwarded-For`. The caller
  writes that header, so a new made-up address with every guess gave a fresh
  counter and the throttle never fired: 8 wrong passwords, 8 × 401.
  Fixed in MS-091 (#105): counted per email only, five in a minute, then 429
  for a minute, as decided in #105.

## 7. CORS: only our site

The backend lets a browser call it only from the addresses in `CORS_ORIGINS`
(the Render site), and only with the `Authorization` and `Content-Type`
headers. The login token travels in a header, not a cookie, so CORS runs
without "credentials" mode.

Checked against a running backend started with
`CORS_ORIGINS=http://127.0.0.1:4173/` (trailing slash on purpose):

| Request | Answer |
|---------|--------|
| Preflight for `POST /auth/login` from `http://127.0.0.1:4173` | 200, `access-control-allow-origin: http://127.0.0.1:4173` |
| The same preflight from `https://evil.example` | 400, no `access-control-allow-origin` |
| `GET /` from `https://evil.example` | no `access-control-allow-origin`, so the browser hides the answer |

**New:** the backend refuses to start if `CORS_ORIGINS` contains `*`, a
wildcard like `https://*.onrender.com`, an address with a path, or an address
without `https://` or `http://`. Before this, `*` would have let every website
call the API from a visitor's browser, and a mistake would have failed only
in the browser. (`test_cors_origins_refuse_anything_but_exact_websites`)

Once the app is online (MS-047), repeat the first two rows against the real
addresses:

```bash
curl -si -X OPTIONS https://moneysmart-api.onrender.com/auth/login \
  -H "Origin: https://moneysmart-web.onrender.com" \
  -H "Access-Control-Request-Method: POST" | grep -i access-control-allow-origin
curl -si -X OPTIONS https://moneysmart-api.onrender.com/auth/login \
  -H "Origin: https://evil.example" \
  -H "Access-Control-Request-Method: POST" | grep -i access-control-allow-origin
```

The first prints the site's address. The second prints nothing.

---

## Noticed, not changed

None of these lets one person reach another's data, but they're worth knowing
for the slides (MS-071) and later work.

| What | Why it's acceptable for now |
|------|-----------------------------|
| Sign-up answers "An account with this email already exists", so unlike login it shows whether an email has an account | Usual for sign-up forms. Hiding it would need email confirmation, which is out of scope |
| Anyone can create any number of accounts (no limit on sign-ups) | Listed in `docs/review-week9.md`. A limit per caller has the same forged-header problem as login had, so it needs a decision, not a quick patch |
| The login token is kept in the browser's `localStorage`, where a script injected into the page could read it | React escapes everything it shows, and the frontend never inserts raw HTML (no `dangerouslySetInnerHTML`, `innerHTML` or `eval`). Tokens expire after 60 minutes |
| Logging out only forgets the token in that browser; a copied token keeps working until it expires | The server keeps no sessions by design (README, "Authentication"). At most 60 minutes |

## Still to check

* **Bills, alerts:** when MS-097 and MS-101 are merged,
  `test_every_route_needs_login.py` checks their routes automatically, and
  `test_every_feature_has_two_user_tests` fails until each has two-user tests.
  Copying budgets (`POST /budgets/copy`, MS-105, #131) brings its own
  two-user test.
* **Live app (MS-047):** repeat the CORS check in section 7 against the real
  addresses, and confirm `DATABASE_URL` and `JWT_SECRET` appear only in the
  backend's Environment tab on Render.

## Test run

```bash
cd backend
pytest tests/test_config.py tests/test_every_route_needs_login.py tests/test_two_users.py
```

* `test_config.py` and `test_every_route_needs_login.py`, plus the new
  `test_every_feature_has_two_user_tests`: **60 passed**. None of these need a
  database row.
* The new test was also run with a made-up `GET /bills` route added: it failed
  with `No two-user tests for ['/bills']`, so it really does catch a new
  feature.
* Starting the backend with `CORS_ORIGINS=*` stops it with
  `'*' is not a website address like https://moneysmart-web.onrender.com`.
* Whole suite, against a local test database built from `schema.sql` and
  `seed-data.sql`: **281 passed** on 2026-11-08 (275 before, plus 5 CORS tests
  and the new two-user test). Again on 2026-11-15 with `main` merged in:
  **337 passed** (330 on `main`, plus the 5 CORS tests, the guard and the
  reports two-user test).
