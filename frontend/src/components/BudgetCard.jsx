import { useState } from 'react'
import { changedFields } from '../changes.js'
import { money } from '../format.js'
import BudgetForm from './BudgetForm.jsx'

const ALERT_LABELS = {
  OK: 'On track',
  WARNING: 'Near limit',
  EXCEEDED: 'Limit reached',
}

export default function BudgetCard({ budget, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const spentPercent = Number(budget.spent_percent ?? 0)
  const remaining = Number(budget.remaining_amount ?? 0)
  const threshold = Number(budget.alert_threshold_percent)
  const alert = budget.alert_status.toLowerCase()

  function remove() {
    if (
      window.confirm(
        `Delete the ${budget.category} budget? Its expenses are kept.`,
      )
    ) {
      setError(null)
      setBusy(true)
      onDelete(budget.id).catch((err) => {
        setError(err.message)
        setBusy(false)
      })
    }
  }

  async function saveEdit(values) {
    const changes = changedFields(budget, values, {
      numeric: ['amount', 'alert_threshold_percent'],
    })
    if (Object.keys(changes).length > 0) await onUpdate(budget.id, changes)
    setEditing(false)
  }

  if (editing) {
    return (
      <article className="goal-card">
        <h3>Edit budget</h3>
        <BudgetForm
          initial={budget}
          submitLabel="Save changes"
          onSubmit={saveEdit}
          onCancel={() => setEditing(false)}
        />
      </article>
    )
  }

  return (
    <article className={`goal-card budget-card alert-${alert}`}>
      <header className="goal-head">
        <h3>{budget.category}</h3>
        <span className={`badge badge-${alert}`}>
          {ALERT_LABELS[budget.alert_status]}
        </span>
      </header>

      {budget.note && <p className="muted goal-note">{budget.note}</p>}

      <div
        className="progress budget-progress"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.min(spentPercent, 100)}
        aria-label={`${budget.category} spending`}
      >
        <div
          className="progress-fill"
          style={{ width: `${Math.min(spentPercent, 100)}%` }}
        />
        <div
          className="threshold-mark"
          style={{ left: `${threshold}%` }}
          title={`Warning at ${threshold}%`}
        />
      </div>

      <dl className="goal-stats">
        <div>
          <dt>Spent</dt>
          <dd>{money(budget.spent_amount)}</dd>
        </div>
        <div>
          <dt>Limit</dt>
          <dd>{money(budget.amount)}</dd>
        </div>
        <div>
          <dt>{remaining < 0 ? 'Over by' : 'Remaining'}</dt>
          <dd className={remaining < 0 ? 'over' : undefined}>
            {money(Math.abs(remaining))}
          </dd>
        </div>
        <div>
          <dt>Used</dt>
          <dd>{spentPercent}%</dd>
        </div>
      </dl>

      <p className="muted goal-date">Warns at {threshold}% of the limit</p>

      {error && <p className="error">{error}</p>}

      <footer className="goal-actions">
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
