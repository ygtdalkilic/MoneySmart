// Thin fetch wrapper around the FastAPI backend.
// Requests go to /api/*, which the Vite dev server proxies to the backend.

const BASE = '/api'

let logger = null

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
function describeError(status, body) {
  const detail = body?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => `${d.loc?.slice(1).join('.') || 'request'}: ${d.msg}`)
      .join('; ')
  }
  return `Request failed with status ${status}`
}

async function request(method, path, body) {
  const started = performance.now()
  let status = 0
  try {
    const res = await fetch(BASE + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
    status = res.status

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
    // fetch itself failed: the dev server could not reach the backend.
    throw new ApiError(0, 'Backend unreachable. Is uvicorn running on :8000?')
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

  listGoals: (userId) =>
    request('GET', `/saving-goals?user_id=${encodeURIComponent(userId)}`),
  createGoal: (goal) => request('POST', '/saving-goals', goal),
  updateGoal: (id, changes) => request('PATCH', `/saving-goals/${id}`, changes),
  deleteGoal: (id) => request('DELETE', `/saving-goals/${id}`),

  // Every transaction route is scoped to a user, including by-id ones.
  // Filters: type, start_date, end_date, category (empty values are skipped).
  listTransactions: (userId, filters = {}) => {
    const params = new URLSearchParams({ user_id: userId })
    for (const [key, value] of Object.entries(filters)) {
      if (value) params.set(key, value)
    }
    return request('GET', `/transactions?${params}`)
  },
  createTransaction: (transaction) =>
    request('POST', '/transactions', transaction),
  updateTransaction: (id, userId, changes) =>
    request(
      'PATCH',
      `/transactions/${id}?user_id=${encodeURIComponent(userId)}`,
      changes,
    ),
  deleteTransaction: (id, userId) =>
    request(
      'DELETE',
      `/transactions/${id}?user_id=${encodeURIComponent(userId)}`,
    ),

  listBudgets: (userId) =>
    request('GET', `/budgets?user_id=${encodeURIComponent(userId)}`),
  createBudget: (budget) => request('POST', '/budgets', budget),
  updateBudget: (id, changes) => request('PATCH', `/budgets/${id}`, changes),
  deleteBudget: (id) => request('DELETE', `/budgets/${id}`),

  dashboard: (userId, month) =>
  request(
    'GET',
    `/dashboard?user_id=${encodeURIComponent(userId)}&month=${encodeURIComponent(month)}`
  ),
}
