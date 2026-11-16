// Thin fetch wrapper around the FastAPI backend.
// Locally, requests go to /api/*, which the Vite dev server proxies to the
// backend. A hosted frontend is built with VITE_API_URL set to the backend's
// address instead (docs/deployment-tryout.md); Vite bakes it in at build time.

const HOSTED_API = import.meta.env.VITE_API_URL?.replace(/\/+$/, '')
const BASE = HOSTED_API || '/api'

// What to say when the server cannot be reached. Worked out when it happens,
// because the browser knows whether the device itself is offline.
function unreachable() {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return 'You are offline. Your data will load when the connection is back.'
  }
  return HOSTED_API
    ? 'MoneySmart could not be reached. A sleeping free server can take a minute to wake up; try again shortly.'
    : 'Backend unreachable. Is uvicorn running on :8000?'
}

let logger = null
let authToken = null
let onUnauthorized = null
let onSessionRenewed = null

// Set by AuthProvider. Every request carries the token in the Authorization
// header; the backend reads the user from it, so no call sends a user id.
export function setAuthToken(token) {
  authToken = token
}

// Called when the backend rejects the token (expired, or the account is gone).
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn
}

// Called with the { access_token, user } body when a login is renewed, so
// AuthProvider can store the new token (MS-124).
export function setSessionRenewedHandler(fn) {
  onSessionRenewed = fn
}

// Seconds until this token expires, read from its middle part (base64url
// JSON). Only used to decide when to renew; the backend still checks the
// signature. An unreadable token counts as expired.
export function secondsLeft(token, now = Date.now()) {
  try {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { exp } = JSON.parse(atob(part))
    return typeof exp === 'number' ? exp - now / 1000 : 0
  } catch {
    return 0
  }
}

// A login lasts 60 minutes. When a request is about to be made with less
// than this left, the token is swapped for a fresh one first, so someone who
// is using the app is never sent to the sign-in page half way through a form.
// Someone who walks away is still signed out when the hour ends.
const RENEW_WHEN_UNDER_SECONDS = 15 * 60

// The renewal in flight, so ten requests made together renew once, not ten
// times.
let renewing = null

async function renewIfNeeded() {
  if (!authToken || !onSessionRenewed) return
  const left = secondsLeft(authToken)
  if (left <= 0 || left > RENEW_WHEN_UNDER_SECONDS) return

  renewing ??= fetch(BASE + '/auth/refresh', {
    method: 'POST',
    headers: { Authorization: `Bearer ${authToken}` },
  })
    .then((res) => (res.ok ? res.json() : null))
    .then((session) => {
      if (session) onSessionRenewed(session)
    })
    // A failed renewal is not an error the user needs to see: the request
    // that follows still goes out with the current token.
    .catch(() => {})
    .finally(() => {
      renewing = null
    })

  await renewing
}

// Lets the UI show every request/response pair in its activity log.
export function setRequestLogger(fn) {
  logger = fn
}

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

// FastAPI returns `detail` as a string for HTTPException and as a list of
// {loc, msg} objects for request validation errors (422).
// A rule written in the backend (a field_validator) comes back as
// "Value error, <our message>"; the prefix is Pydantic's, means nothing to a
// user, and is dropped, so sign-up says "password: Use a password with more
// variety in it" rather than "password: Value error, Use a password...".
export function describeError(status, body) {
  const detail = body?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map(
        (d) =>
          `${d.loc?.slice(1).join('.') || 'request'}: ${String(d.msg).replace(/^Value error, /, '')}`,
      )
      .join('; ')
  }
  return `Request failed with status ${status}`
}

// "attachment; filename="x.csv"" -> "x.csv"
function fileNameFrom(res, fallback) {
  const header = res.headers.get('Content-Disposition') ?? ''
  return header.match(/filename="?([^";]+)"?/)?.[1] ?? fallback
}

// Transaction filters as a query string; empty values are skipped. Shared by
// the list and the export so both ask the backend the same question.
function filterQuery(filters) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value)
  }
  return params
}

// With `file`, a successful response comes back as { blob, filename } for
// the browser to save, instead of being parsed as JSON.
async function request(method, path, body, { file = null } = {}) {
  await renewIfNeeded()
  const started = performance.now()
  let status = 0
  const token = authToken
  const headers = {}
  // A file upload (FormData) sets its own Content-Type, including the
  // boundary that separates the parts, so it must not be set here.
  const isUpload = body instanceof FormData
  if (body && !isUpload) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  try {
    const res = await fetch(BASE + path, {
      method,
      headers,
      body: !body ? undefined : isUpload ? body : JSON.stringify(body),
    })
    status = res.status

    // Only a request that sent a token can have it rejected; a failed login
    // is also a 401, but it never carries one.
    if (res.status === 401 && token) onUnauthorized?.()

    if (file && res.ok) {
      return { blob: await res.blob(), filename: fileNameFrom(res, file) }
    }

    const text = await res.text()
    let data = null
    if (text) {
      try {
        data = JSON.parse(text)
      } catch {
        data = text
      }
    }

    if (!res.ok) throw new ApiError(res.status, describeError(res.status, data))
    return data
  } catch (err) {
    if (err instanceof ApiError) throw err
    // fetch itself failed: the backend could not be reached (or, when hosted,
    // refused this site's origin; see CORS_ORIGINS).
    throw new ApiError(0, unreachable())
  } finally {
    logger?.({
      method,
      path,
      status,
      ms: Math.round(performance.now() - started),
      at: new Date(),
    })
  }
}

export const api = {
  root: () => request('GET', '/'),
  healthDb: () => request('GET', '/health/db'),

  register: (account) => request('POST', '/auth/register', account),
  login: (credentials) => request('POST', '/auth/login', credentials),
  me: () => request('GET', '/auth/me'),
  // Changes the signed-in user's own profile; send display_name as null to
  // clear it. The backend finds the row from the token, so nothing is sent
  // to say who is being changed.
  updateMe: (changes) => request('PATCH', '/auth/me', changes),
  // { current_password, new_password }. A wrong current password is a 400.
  changePassword: (passwords) => request('POST', '/auth/change-password', passwords),
  // { password }. Removes the account and everything in it; cannot be undone.
  deleteAccount: (password) => request('POST', '/auth/delete-account', { password }),

  listGoals: () => request('GET', '/saving-goals'),
  createGoal: (goal) => request('POST', '/saving-goals', goal),
  updateGoal: (id, changes) => request('PATCH', `/saving-goals/${id}`, changes),
  deleteGoal: (id) => request('DELETE', `/saving-goals/${id}`),

  // ONE PAGE of transactions, newest first (MS-100). Filters: type,
  // start_date, end_date, category, q (search text), limit (default 50, at
  // most 200) and offset. Empty values are skipped. A page shorter than the
  // limit is the last one.
  listTransactions: (filters = {}) =>
    request('GET', `/transactions?${filterQuery(filters)}`),
  // { count, income, spending, saved, net } for the same filters, added up by
  // the database over every matching row, not just the page on screen.
  summarizeTransactions: (filters = {}) =>
    request('GET', `/transactions/summary?${filterQuery(filters)}`),
  // The same transactions as listTransactions(filters), as a CSV file. The
  // file always holds every matching row: the backend ignores paging here.
  exportTransactions: (filters = {}) =>
    request('GET', `/transactions/export?${filterQuery(filters)}`, null, {
      file: 'transactions.csv',
    }),
  // Takes back everything one upload saved; `batch` comes from its reply.
  undoImport: (batch) => request('DELETE', `/transactions/import/${batch}`),
  // Uploads a .csv or .xlsx file; replies
  // { saved, rejected, errors, changed, notes, batch }.
  importTransactions: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('POST', '/transactions/import', form)
  },
  createTransaction: (transaction) =>
    request('POST', '/transactions', transaction),
  updateTransaction: (id, changes) =>
    request('PATCH', `/transactions/${id}`, changes),
  deleteTransaction: (id) => request('DELETE', `/transactions/${id}`),

  // All budgets, or one month's with { month: '2026-11' }.
  listBudgets: (filters = {}) => request('GET', `/budgets?${filterQuery(filters)}`),
  // One month in numbers: limit, spent, remaining, unbudgeted_spent, and the
  // month's income, spending and saved.
  getBudgetSummary: (month) =>
    request('GET', `/budgets/summary?${filterQuery({ month })}`),
  // The budgets that are nearly used up or already over, for the period that
  // covers `activeOn`. Pass the browser's local date: the backend otherwise
  // falls back to its own, which can be tomorrow for an evening demo.
  listBudgetWarnings: (activeOn) =>
    request('GET', `/budgets/warnings?${filterQuery({ active_on: activeOn })}`),
  createBudget: (budget) => request('POST', '/budgets', budget),
  updateBudget: (id, changes) => request('PATCH', `/budgets/${id}`, changes),
  deleteBudget: (id) => request('DELETE', `/budgets/${id}`),
  // MS-105: { from_month, to_month } as "2026-11". Pass the browser's months,
  // for the same reason as listBudgetWarnings.
  copyBudgets: (months) => request('POST', '/budgets/copy', months),

  // Bills (MS-097). Each bill comes back with `status` (OVERDUE, DUE_SOON,
  // UPCOMING, PAUSED) worked out for `today`; pass the browser's local date,
  // as for the budget warnings.
  listBills: (today) => request('GET', `/bills?${filterQuery({ today })}`),
  createBill: (bill) => request('POST', '/bills', bill),
  updateBill: (id, changes) => request('PATCH', `/bills/${id}`, changes),
  deleteBill: (id) => request('DELETE', `/bills/${id}`),
  // Records the payment as a transaction and moves the bill to its next due
  // date. `payment` is { paid_on, amount }; replies { bill, transaction }.
  payBill: (id, payment) => request('POST', `/bills/${id}/pay`, payment),
  // Moves the bill to its next due date without recording any money.
  skipBill: (id) => request('POST', `/bills/${id}/skip`),

  getReport: (filters = {}) =>
    request('GET', `/reports?${filterQuery(filters)}`),
  
  // `today` is the browser's local date, as for bills and alerts.
  getSpendingSummary: (today) =>
    request('GET', `/spending-summary?${filterQuery({ today })}`),
  getSpendingEstimate: (today) =>
    request('GET', `/spending-summary/estimate?${filterQuery({ today })}`),

  // What needs attention right now (MS-101): budgets, bills, goals.
  listAlerts: (today) => request('GET', `/alerts?${filterQuery({ today })}`),
}
