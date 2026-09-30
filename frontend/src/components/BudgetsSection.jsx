import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { isCurrentPeriod, money, periodLabel } from '../format.js'
import BudgetCard from './BudgetCard.jsx'
import BudgetForm from './BudgetForm.jsx'
import Stat from './Stat.jsx'

// The API returns budgets newest period first; keep that order per group.
function groupByPeriod(budgets) {
  const groups = new Map()
  for (const b of budgets) {
    const key = `${b.period_start}|${b.period_end}`
    if (!groups.has(key)) {
      groups.set(key, {
        key,
        label: periodLabel(b.period_start, b.period_end),
        current: isCurrentPeriod(b.period_start, b.period_end),
        budgets: [],
      })
    }
    groups.get(key).budgets.push(b)
  }
  return [...groups.values()]
}

export default function BudgetsSection({ userId, validUser }) {
  const [budgets, setBudgets] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const latestRequest = useRef(0)

  const loadBudgets = useCallback(async () => {
    // Only the newest request may update state, so a slow response for a
    // previous user can't overwrite the current one.
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setBudgets([])
      return
    }
    setLoading(true)
    try {
      const data = await api.listBudgets(userId)
      if (isLatest()) setBudgets(data)
    } catch (err) {
      if (isLatest()) {
        setBudgets([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [userId, validUser])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch when the user changes
    loadBudgets()
  }, [loadBudgets])

  // Reload after each write so ordering and grouping stay in sync with the
  // server, even when an edit moves a budget to another period.
  async function createBudget(values) {
    await api.createBudget({ user_id: userId, ...values })
    await loadBudgets()
  }

  async function updateBudget(id, changes) {
    await api.updateBudget(id, changes)
    await loadBudgets()
  }

  async function deleteBudget(id) {
    await api.deleteBudget(id)
    await loadBudgets()
  }

  // The summary covers budgets whose period includes today.
  const current = budgets.filter((b) =>
    isCurrentPeriod(b.period_start, b.period_end),
  )
  const totals = current.reduce(
    (acc, b) => {
      acc.limit += Number(b.amount)
      acc.spent += Number(b.spent_amount)
      if (b.alert_status !== 'OK') acc.alerts += 1
      return acc
    },
    { limit: 0, spent: 0, alerts: 0 },
  )

  return (
    <>
      <section className="panel">
        <div className="panel-head">
          <h2>Budgets</h2>
          <button
            type="button"
            className="ghost"
            onClick={loadBudgets}
            disabled={!validUser || loading}
          >
            {loading ? 'Loading…' : 'Refresh'}
          </button>
        </div>

        <div className="summary">
          <Stat label="Budgeted now" value={money(totals.limit)} />
          <Stat label="Spent" value={money(totals.spent)} />
          <Stat label="Left" value={money(totals.limit - totals.spent)} />
          <Stat label="Alerts" value={totals.alerts} />
        </div>
        <p className="muted small">
          Summary covers budgets whose period includes today. Spending is every
          expense in the same category within the period.
        </p>

        {error && <p className="error">{error}</p>}

        {validUser && !loading && !error && budgets.length === 0 && (
          <p className="empty">No budgets yet. Add one below.</p>
        )}

        {groupByPeriod(budgets).map((group) => (
          <div key={group.key} className="period-group">
            <h3 className="period-heading">
              {group.label}
              {group.current && <span className="badge badge-ok">Current</span>}
            </h3>
            <div className="goal-grid">
              {group.budgets.map((b) => (
                <BudgetCard
                  key={b.id}
                  budget={b}
                  onUpdate={updateBudget}
                  onDelete={deleteBudget}
                />
              ))}
            </div>
          </div>
        ))}
      </section>

      <section className="panel">
        <h2>New budget</h2>
        <BudgetForm submitLabel="Add budget" onSubmit={createBudget} />
      </section>
    </>
  )
}
