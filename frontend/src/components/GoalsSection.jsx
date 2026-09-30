import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { money } from '../format.js'
import GoalCard from './GoalCard.jsx'
import GoalForm from './GoalForm.jsx'
import Stat from './Stat.jsx'

export default function GoalsSection({ userId, validUser }) {
  const [goals, setGoals] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const latestRequest = useRef(0)

  const loadGoals = useCallback(async () => {
    // Only the newest request may update state, so a slow response for a
    // previous user can't overwrite the current one.
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setGoals([])
      return
    }
    setLoading(true)
    try {
      const data = await api.listGoals(userId)
      if (isLatest()) setGoals(data)
    } catch (err) {
      if (isLatest()) {
        setGoals([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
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
    <>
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
    </>
  )
}
