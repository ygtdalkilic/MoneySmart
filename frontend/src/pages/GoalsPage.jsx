import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { api } from '../api.js'
import { SAVINGS_CATEGORY } from '../categories.js'
import AsyncState from '../components/AsyncState.jsx'
import GoalCard from '../components/GoalCard.jsx'
import GoalForm from '../components/GoalForm.jsx'
import { IconPlus } from '../components/Icons.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Stat from '../components/Stat.jsx'
import { useData, useLoad } from '../data.js'
import { money, percentOf } from '../format.js'
import { inDisplayOrder } from '../goalStatus.js'

export default function GoalsPage() {
  const { changed } = useData()
  const [params] = useSearchParams()
  const [showForm, setShowForm] = useState(params.get('add') === '1')

  const { data, loading, error, reload } = useLoad(() => api.listGoals(), [])
  const goals = inDisplayOrder(data ?? [])

  async function createGoal(values) {
    await api.createGoal(values)
    setShowForm(false)
    changed()
  }

  async function updateGoal(id, changes) {
    await api.updateGoal(id, changes)
    changed()
  }

  async function deleteGoal(id) {
    await api.deleteGoal(id)
    changed()
  }

  // Money toward a goal is an ordinary transaction: an expense in the
  // Savings category, linked to the goal. Progress is the sum of those
  // (the savings_goal_progress view), so nothing else needs updating.
  async function contribute(goalId, { amount, occurred_on }) {
    await api.createTransaction({
      type: 'EXPENSE',
      category: SAVINGS_CATEGORY,
      amount,
      occurred_on,
      savings_goal_id: goalId,
    })
    changed()
  }

  // The totals are about goals still being saved for. A finished or
  // cancelled goal is history, not something left to do.
  const active = goals.filter((g) => g.status === 'ACTIVE' || g.status === 'PAUSED')
  const target = active.reduce((sum, g) => sum + Number(g.target_amount), 0)
  const saved = active.reduce(
    (sum, g) => sum + Math.min(Number(g.saved_amount), Number(g.target_amount)),
    0,
  )

  return (
    <>
      <PageHeader
        title="Saving goals"
        description="What you are saving toward, and how far along you are."
        action={
          <button
            type="button"
            className={showForm ? 'ghost' : ''}
            onClick={() => setShowForm(!showForm)}
          >
            {showForm ? 'Close' : <><IconPlus size={15} /> Add goal</>}
          </button>
        }
      />

      {showForm && (
        <section className="panel">
          <div className="panel-head">
            <h2>Add saving goal</h2>
          </div>
          <GoalForm submitLabel="Add goal" onSubmit={createGoal} />
        </section>
      )}

      <section className="panel">
        {goals.length > 0 && (
          <div className="summary">
            <Stat
              label="Goals in progress"
              value={active.length}
              subtext={
                goals.length > active.length
                  ? `${goals.length - active.length} finished or cancelled`
                  : undefined
              }
            />
            <Stat label="Saved so far" value={money(saved)} tone="positive" />
            <Stat label="Targets" value={money(target)} />
            <Stat
              label="Still to save"
              value={money(Math.max(0, target - saved))}
              subtext={`${percentOf(saved, target)}% of the way`}
            />
          </div>
        )}

        <AsyncState
          loading={loading && !data}
          error={error}
          isEmpty={goals.length === 0}
          what="saving goals"
          emptyMessage="No saving goals yet."
          emptyHint="A goal has a target amount and a date. Add money to it and watch the bar move."
          emptyAction={
            !showForm && (
              <button type="button" className="small" onClick={() => setShowForm(true)}>
                <IconPlus size={13} /> Add goal
              </button>
            )
          }
          onRetry={reload}
        >
          <div className="goal-grid">
            {goals.map((g) => (
              <GoalCard
                key={g.id}
                goal={g}
                onUpdate={updateGoal}
                onDelete={deleteGoal}
                onContribute={contribute}
              />
            ))}
          </div>
        </AsyncState>
      </section>
    </>
  )
}
