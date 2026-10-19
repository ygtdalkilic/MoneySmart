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

export default function BudgetsSection({ validUser }) {
  const [budgets, setBudgets] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const latestRequest = useRef(0)

  const loadBudgets = useCallback(async () => {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setBudgets([])
      return
    }
    setLoading(true)
    try {
      const data = await api.listBudgets()
      if (isLatest()) setBudgets(data)
    } catch (err) {
      if (isLatest()) {
        setBudgets([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [validUser])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch when the user changes
    loadBudgets()
  }, [loadBudgets])

  async function createBudget(values) {
    await api.createBudget(values)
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
          <div className="panel-title-group">
            <p className="mono-tag">Spending Guardrails</p>
            <h2>Budgets</h2>
          </div>
          <div className="form-actions">
            <a
              href="#add-budget-section"
              className="button ghost small"
            >
              + New budget
            </a>
            <button
              type="button"
              className="ghost"
              onClick={loadBudgets}
              disabled={!validUser || loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </div>

        <div className="summary">
          <Stat
            label="Budgeted limit"
            value={money(totals.limit)}
            tone="neutral"
            subtext="Current active period"
          />
          <Stat
            label="Spent so far"
            value={money(totals.spent)}
            tone={totals.spent > totals.limit && totals.limit > 0 ? 'negative' : 'neutral'}
          />
          <Stat
            label="Remaining buffer"
            value={money(totals.limit - totals.spent)}
            tone={totals.limit - totals.spent >= 0 ? 'positive' : 'alert'}
            subtext={totals.limit - totals.spent >= 0 ? 'Within budget' : 'Over budget'}
          />
          <Stat
            label="Active alerts"
            value={totals.alerts}
            tone={totals.alerts > 0 ? 'alert' : 'positive'}
            subtext={totals.alerts > 0 ? `${totals.alerts} warning/exceeded` : 'All guardrails safe'}
          />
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

      <section className="panel" id="add-budget-section">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">New Category Limit</p>
            <h2>Add budget</h2>
          </div>
        </div>
        <BudgetForm submitLabel="Add budget" onSubmit={createBudget} />
      </section>
    </>
  )
}
