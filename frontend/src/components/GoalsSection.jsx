import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { money } from '../format.js'
import AsyncState from './AsyncState.jsx'
import GoalCard from './GoalCard.jsx'
import GoalForm from './GoalForm.jsx'
import Stat from './Stat.jsx'

export default function GoalsSection({ validUser }) {
  const [goals, setGoals] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const latestRequest = useRef(0)

  const loadGoals = useCallback(async () => {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setGoals([])
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const data = await api.listGoals()
      if (isLatest()) setGoals(data)
    } catch (err) {
      if (isLatest()) {
        setGoals([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [validUser])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch when the user changes
    loadGoals()
  }, [loadGoals])

  async function createGoal(values) {
    await api.createGoal(values)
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
    <>
      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Milestones & Targets</p>
            <h2>Saving goals</h2>
          </div>
          <div className="form-actions">
            <a
              href="#add-goal-section"
              className="button ghost small"
            >
              + New goal
            </a>
            <button
              type="button"
              className="ghost"
              onClick={loadGoals}
              disabled={!validUser || loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </div>

        <div className="summary">
          <Stat
            label="Active goals"
            value={goals.filter((g) => g.status !== 'CANCELLED').length}
            tone="neutral"
            subtext="Tracked milestones"
          />
          <Stat
            label="Total saved"
            value={money(totals.saved)}
            tone="positive"
            subtext="Linked from transactions"
          />
          <Stat
            label="Target amount"
            value={money(totals.target)}
            tone="neutral"
            subtext="Target across active goals"
          />
          <Stat
            label="Overall progress"
            value={`${overall.toFixed(1)}%`}
            tone="positive"
            subtext={`${money(Math.max(0, totals.target - totals.saved))} remaining`}
          />
        </div>
        <p className="muted small">
          Totals exclude cancelled goals. Progress is money linked to a goal
          through transactions.
        </p>

        <AsyncState
          loading={loading}
          error={error}
          isEmpty={goals.length === 0}
          what="saving goals"
          emptyMessage="No saving goals yet."
          emptyHint="Add one below to start tracking what you are saving toward."
          onRetry={loadGoals}
        >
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
        </AsyncState>
      </section>

      <section className="panel" id="add-goal-section">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">New Milestone</p>
            <h2>Add saving goal</h2>
          </div>
        </div>
        <GoalForm submitLabel="Add goal" onSubmit={createGoal} />
      </section>
    </>
  )
}
