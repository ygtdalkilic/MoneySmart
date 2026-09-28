import { useCallback, useEffect, useRef, useState } from 'react'
import { api, setRequestLogger } from './api.js'
import { money } from './format.js'
import GoalCard from './components/GoalCard.jsx'
import GoalForm from './components/GoalForm.jsx'
import RequestLog from './components/RequestLog.jsx'
import StatusPanel from './components/StatusPanel.jsx'
import './App.css'

// There is no login yet, so pick a user by ID. These two exist in
// docs/database/seed-data.sql; any other user UUID can be typed in.
const SEED_USERS = [
  { id: '11111111-1111-4111-8111-111111111111', label: 'Alex Demo' },
  { id: '22222222-2222-4222-8222-222222222222', label: 'Priya Demo' },
]

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

const LOG_LIMIT = 12

function App() {
  const [userId, setUserId] = useState(SEED_USERS[0].id)
  const [goals, setGoals] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [log, setLog] = useState([])
  const logId = useRef(0)

  useEffect(() => {
    setRequestLogger((entry) =>
      setLog((prev) =>
        [{ ...entry, id: ++logId.current }, ...prev].slice(0, LOG_LIMIT),
      ),
    )
    return () => setRequestLogger(null)
  }, [])

  const validUser = UUID_RE.test(userId)

  const loadGoals = useCallback(async () => {
    if (!validUser) return
    setLoading(true)
    setError(null)
    try {
      setGoals(await api.listGoals(userId))
    } catch (err) {
      setGoals([])
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [userId, validUser])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch when the user changes
    loadGoals()
  }, [loadGoals])

  // Create/update responses don't include the progress columns (those come
  // from the savings_goal_progress view), so reload the list after each write.
  async function createGoal(values) {
    await api.createGoal({ user_id: userId, ...values })
    await loadGoals()
  }

  async function updateGoal(id, changes) {
    await api.updateGoal(id, changes)
    await loadGoals()
  }

  async function deleteGoal(id) {
    await api.deleteGoal(id)
    await loadGoals()
  }

  const totals = goals.reduce(
    (acc, g) => {
      if (g.status === 'CANCELLED') return acc
      acc.target += Number(g.target_amount)
      acc.saved += Math.min(Number(g.saved_amount), Number(g.target_amount))
      return acc
    },
    { target: 0, saved: 0 },
  )
  const overall = totals.target ? (totals.saved / totals.target) * 100 : 0

  return (
    <div className="app">
      <header className="app-header">
        <div>
          <h1>MoneySmart</h1>
          <p className="muted">
            Placeholder UI for exercising the backend. Not the final design.
          </p>
        </div>
        <label className="user-picker">
          Viewing as
          <select
            value={SEED_USERS.some((u) => u.id === userId) ? userId : ''}
            onChange={(e) => setUserId(e.target.value)}
          >
            {SEED_USERS.map((u) => (
              <option key={u.id} value={u.id}>
                {u.label}
              </option>
            ))}
            <option value="">Custom ID…</option>
          </select>
          <input
            value={userId}
            onChange={(e) => setUserId(e.target.value.trim())}
            aria-label="User ID"
            aria-invalid={!validUser}
            spellCheck={false}
          />
        </label>
      </header>

      <main className="layout">
        <div className="main-col">
          <section className="panel">
            <div className="panel-head">
              <h2>Saving goals</h2>
              <button
                type="button"
                className="ghost"
                onClick={loadGoals}
                disabled={!validUser || loading}
              >
                {loading ? 'Loading…' : 'Refresh'}
              </button>
            </div>

            <div className="summary">
              <Stat label="Goals" value={goals.length} />
              <Stat label="Saved" value={money(totals.saved)} />
              <Stat label="Targeted" value={money(totals.target)} />
              <Stat label="Overall" value={`${overall.toFixed(1)}%`} />
            </div>
            <p className="muted small">
              Totals exclude cancelled goals. Progress is money linked to a goal
              through transactions.
            </p>

            {!validUser && <p className="error">Enter a valid user UUID.</p>}
            {error && <p className="error">{error}</p>}

            {validUser && !loading && !error && goals.length === 0 && (
              <p className="empty">No saving goals yet. Add one below.</p>
            )}

            <div className="goal-grid">
              {goals.map((g) => (
                <GoalCard
                  key={g.id}
                  goal={g}
                  onUpdate={updateGoal}
                  onDelete={deleteGoal}
                />
              ))}
            </div>
          </section>

          <section className="panel">
            <h2>New saving goal</h2>
            <GoalForm submitLabel="Add goal" onSubmit={createGoal} />
          </section>
        </div>

        <aside className="side-col">
          <StatusPanel />
          <RequestLog entries={log} onClear={() => setLog([])} />
        </aside>
      </main>
    </div>
  )
}

function Stat({ label, value }) {
  return (
    <div className="stat">
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  )
}

export default App
