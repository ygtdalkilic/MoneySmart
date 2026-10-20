import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { alertClass, alertLabel, alertSentence } from '../budgetAlerts.js'
import { money, todayIso } from '../format.js'
import AsyncState from './AsyncState.jsx'

// MS-033: the budgets that need attention right now, straight from
// GET /budgets/warnings. The backend decides what counts as a warning and
// sorts the worst first, so this list never recomputes any of it.
//
// `refreshKey` changes whenever the budgets below are added to, edited or
// deleted, which is also when a warning can appear or disappear.
export default function BudgetWarnings({ refreshKey = 0 }) {
  const [warnings, setWarnings] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Guards against an older, slower request overwriting a newer one's result.
  const latestRequest = useRef(0)

  const load = useCallback(async () => {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    setLoading(true)
    try {
      const data = await api.listBudgetWarnings(todayIso())
      if (isLatest()) setWarnings(data)
    } catch (err) {
      if (isLatest()) {
        setWarnings([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reload when the budgets change
    load()
  }, [load, refreshKey])

  const exceeded = warnings.filter((b) => b.alert_status === 'EXCEEDED').length

  return (
    <section className="panel" aria-labelledby="budget-warnings-heading">
      <div className="panel-head">
        <div className="panel-title-group">
          <p className="mono-tag">Needs Attention</p>
          <h2 id="budget-warnings-heading">Budget warnings</h2>
        </div>
        {!loading && !error && warnings.length > 0 && (
          <span className={`badge ${exceeded > 0 ? 'badge-exceeded' : 'badge-warning'}`}>
            {warnings.length} {warnings.length === 1 ? 'warning' : 'warnings'}
          </span>
        )}
      </div>

      <AsyncState
        loading={loading}
        error={error}
        isEmpty={warnings.length === 0}
        what="budget warnings"
        emptyMessage="No budget warnings."
        emptyHint="Nothing is near its limit for the period covering today."
        onRetry={load}
      >
        <ul className="warning-list">
          {warnings.map((budget) => {
            const percent = Math.min(100, Number(budget.spent_percent ?? 0))
            return (
              <li
                key={budget.id}
                className={`warning-item alert-${budget.alert_status.toLowerCase()}`}
              >
                <div className="warning-item-head">
                  <h3>{budget.category}</h3>
                  <span className={`badge ${alertClass(budget.alert_status)}`}>
                    {alertLabel(budget.alert_status)}
                  </span>
                </div>

                <p className="warning-item-detail small">
                  {alertSentence(budget, money)}
                </p>

                <div
                  className="progress budget-progress"
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={percent}
                  aria-label={`${budget.category} spending`}
                >
                  <div className="progress-fill" style={{ width: `${percent}%` }} />
                </div>

                <p className="mono-tag">
                  Warns at {budget.alert_threshold_percent}%
                </p>
              </li>
            )
          })}
        </ul>
      </AsyncState>
    </section>
  )
}
