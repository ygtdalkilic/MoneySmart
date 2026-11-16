import { useState } from 'react'
import { changedFields } from '../changes.js'
import { daysUntil, formatDate, money } from '../format.js'
import GoalForm from './GoalForm.jsx'
import { ErrorNote } from './AsyncState.jsx'

const STATUSES = ['ACTIVE', 'PAUSED', 'ACHIEVED', 'CANCELLED']

export default function GoalCard({ goal, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const percent = Math.min(Number(goal.progress_percent ?? 0), 100)
  const remaining = Math.max(Number(goal.remaining_amount ?? 0), 0)
  const days = daysUntil(goal.target_date)
  
  const monthsLeft = days > 0
    ? Math.max(1, Math.ceil(days / 30))
    : 0

  const monthlySave = monthsLeft > 0
    ? remaining / monthsLeft
    : remaining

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

  async function saveEdit(values) {
    const changes = changedFields(goal, values, { numeric: ['target_amount'] })
    if (Object.keys(changes).length > 0) await onUpdate(goal.id, changes)
    setEditing(false)
  }

  if (editing) {
    return (
      <article className="goal-card">
        <header className="goal-head">
          <h3>Edit goal</h3>
        </header>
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
        <div>
          <h3 style={{ fontSize: '16px' }}>{goal.name}</h3>
          <span className="mono-tag" style={{ fontSize: '11px' }}>
            Target: {money(goal.target_amount)}
          </span>
        </div>
        <span className={`badge badge-${goal.status.toLowerCase()}`}>
          {goal.status}
        </span>
      </header>

      <div style={{ margin: '4px 0' }}>
        <p style={{
          fontFamily: 'var(--mono)',
          fontSize: '22px',
          fontWeight: 700,
          color: 'var(--text-h)',
          letterSpacing: '-0.03em',
        }}>
          {money(goal.saved_amount)}
          <span style={{ fontSize: '12px', fontWeight: 500, color: 'var(--muted)', marginLeft: '6px' }}>
            saved ({percent}%)
          </span>
        </p>
      </div>

      <div
        className="progress"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-label={`${goal.name} progress`}
      >
        <div
          className="progress-fill"
          style={{
            width: `${percent}%`,
            background: goal.status === 'ACHIEVED' ? 'var(--ok)' : goal.status === 'CANCELLED' ? 'var(--muted)' : 'var(--lime)',
          }}
        />
      </div>

      <dl className="goal-stats">
        <div>
          <dt>Remaining</dt>
          <dd>{money(remaining)}</dd>
        </div>
        
        <div>
          <dt>Timeline</dt>
          <dd style={{ fontSize: '12px' }}>
            {days >= 0 
              ? `${monthsLeft} ${monthsLeft === 1 ? 'month' : 'months'} left`
              : `${-days}d overdue`}
          </dd>
        </div>
      </dl>

      {remaining > 0 && days >= 0 && (
        <p className="goal-monthly-plan">
          Save <strong>{money(monthlySave)}</strong> a month to reach this goal.
        </p>
      )}

      <p className="muted goal-date" style={{ fontSize: '12px' }}>
        Target {formatDate(goal.target_date)}
        {goal.achieved_at && ` · Achieved ${formatDate(goal.achieved_at)}`}
      </p>

      {goal.note && (
        <p className="card-note">
          {goal.note}
        </p>
      )}

      {error && <ErrorNote message={error} />}

      <footer className="goal-actions">
        <select
          className="status-select"
          value={goal.status}
          onChange={changeStatus}
          disabled={busy}
          aria-label={`Status of ${goal.name}`}
          title="Change this goal's status"
        >
          {STATUSES.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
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
