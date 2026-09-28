import { useState } from 'react'
import { daysUntil, formatDate, money } from '../format.js'
import GoalForm from './GoalForm.jsx'

const STATUSES = ['ACTIVE', 'PAUSED', 'ACHIEVED', 'CANCELLED']

export default function GoalCard({ goal, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const percent = Math.min(Number(goal.progress_percent ?? 0), 100)
  const remaining = Math.max(Number(goal.remaining_amount ?? 0), 0)
  const days = daysUntil(goal.target_date)

  async function run(action) {
    setError(null)
    setBusy(true)
    try {
      await action()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function changeStatus(e) {
    const status = e.target.value
    run(() => onUpdate(goal.id, { status }))
  }

  function remove() {
    if (window.confirm(`Delete "${goal.name}"? This cannot be undone.`)) {
      run(() => onDelete(goal.id))
    }
  }

  // PATCH only what changed. The backend rejects a target_date that is not in
  // the future, so resending an unchanged past date would fail needlessly.
  async function saveEdit(values) {
    const changes = {}
    for (const [key, value] of Object.entries(values)) {
      const before =
        key === 'target_date' ? goal[key]?.slice(0, 10) : goal[key] ?? null
      const differs =
        key === 'target_amount'
          ? Number(value) !== Number(before)
          : value !== before
      if (differs) changes[key] = value
    }
    if (Object.keys(changes).length > 0) await onUpdate(goal.id, changes)
    setEditing(false)
  }

  if (editing) {
    return (
      <article className="goal-card">
        <h3>Edit goal</h3>
        <GoalForm
          initial={goal}
          submitLabel="Save changes"
          onSubmit={saveEdit}
          onCancel={() => setEditing(false)}
        />
      </article>
    )
  }

  return (
    <article className={`goal-card status-${goal.status.toLowerCase()}`}>
      <header className="goal-head">
        <h3>{goal.name}</h3>
        <span className={`badge badge-${goal.status.toLowerCase()}`}>
          {goal.status}
        </span>
      </header>

      {goal.note && <p className="muted goal-note">{goal.note}</p>}

      <div
        className="progress"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-label={`${goal.name} progress`}
      >
        <div className="progress-fill" style={{ width: `${percent}%` }} />
      </div>

      <dl className="goal-stats">
        <div>
          <dt>Saved</dt>
          <dd>{money(goal.saved_amount)}</dd>
        </div>
        <div>
          <dt>Target</dt>
          <dd>{money(goal.target_amount)}</dd>
        </div>
        <div>
          <dt>Remaining</dt>
          <dd>{money(remaining)}</dd>
        </div>
        <div>
          <dt>Progress</dt>
          <dd>{percent}%</dd>
        </div>
      </dl>

      <p className="muted goal-date">
        Target {formatDate(goal.target_date)}
        {goal.status === 'ACTIVE' &&
          (days >= 0 ? ` · ${days} days left` : ` · ${-days} days overdue`)}
        {goal.achieved_at && ` · Achieved ${formatDate(goal.achieved_at)}`}
      </p>

      {error && <p className="error">{error}</p>}

      <footer className="goal-actions">
        <label className="inline-select">
          Status
          <select value={goal.status} onChange={changeStatus} disabled={busy}>
            {STATUSES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <div className="spacer" />
        <button
          type="button"
          className="ghost"
          onClick={() => setEditing(true)}
          disabled={busy}
        >
          Edit
        </button>
        <button
          type="button"
          className="danger"
          onClick={remove}
          disabled={busy}
        >
          Delete
        </button>
      </footer>
    </article>
  )
}
