import { useEffect, useRef, useState } from 'react'
import { setRequestLogger } from './api.js'
import BudgetsSection from './components/BudgetsSection.jsx'
import GoalsSection from './components/GoalsSection.jsx'
import RequestLog from './components/RequestLog.jsx'
import StatusPanel from './components/StatusPanel.jsx'
import TransactionsSection from './components/TransactionsSection.jsx'
import './App.css'

// There is no login yet, so pick a user by ID. These two exist in
// docs/database/seed-data.sql; any other user UUID can be typed in.
const SEED_USERS = [
  { id: '11111111-1111-4111-8111-111111111111', label: 'Alex Demo' },
  { id: '22222222-2222-4222-8222-222222222222', label: 'Priya Demo' },
]

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

const TABS = [
  { id: 'budgets', label: 'Budgets', Section: BudgetsSection },
  { id: 'goals', label: 'Saving goals', Section: GoalsSection },
  { id: 'transactions', label: 'Transactions', Section: TransactionsSection },
]

const LOG_LIMIT = 12

function App() {
  const [userId, setUserId] = useState(SEED_USERS[0].id)
  const [tab, setTab] = useState(TABS[0].id)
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
  const { Section } = TABS.find((t) => t.id === tab)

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
          <nav className="tabs" role="tablist" aria-label="Sections">
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                className={tab === t.id ? 'tab active' : 'tab'}
                onClick={() => setTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>

          {!validUser && <p className="error">Enter a valid user UUID.</p>}

          <Section userId={userId} validUser={validUser} />
        </div>

        <aside className="side-col">
          <StatusPanel />
          <RequestLog entries={log} onClear={() => setLog([])} />
        </aside>
      </main>
    </div>
  )
}

export default App
