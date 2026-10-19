import { useState } from 'react'
import { alertClass, alertLabel } from '../budgetAlerts.js'
import { changedFields } from '../changes.js'
import { money } from '../format.js'
import BudgetForm from './BudgetForm.jsx'
import { ErrorNote } from './AsyncState.jsx'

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
        <header className="goal-head">
          <h3>Edit budget</h3>
        </header>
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
        <div>
          <h3 style={{ fontSize: '16px' }}>{budget.category}</h3>
          <span className="mono-tag" style={{ fontSize: '11px' }}>
            Limit: {money(budget.amount)}
          </span>
        </div>
        <span className={`badge ${alertClass(budget.alert_status)}`}>
          {alertLabel(budget.alert_status)}
        </span>
      </header>

      <div style={{ margin: '4px 0' }}>
        <p style={{
          fontFamily: 'var(--mono)',
          fontSize: '22px',
          fontWeight: 700,
          color: remaining < 0 ? 'var(--danger)' : 'var(--text-h)',
          letterSpacing: '-0.03em',
        }}>
          {remaining < 0 ? `−${money(Math.abs(remaining))}` : money(remaining)}
          <span style={{ fontSize: '12px', fontWeight: 500, color: 'var(--muted)', marginLeft: '6px' }}>
            {remaining < 0 ? 'over budget' : 'remaining'}
          </span>
        </p>
      </div>

      <div
        className="progress budget-progress"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.min(spentPercent, 100)}
        aria-label={`${budget.category} spending`}
        style={{ position: 'relative' }}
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
          <dt>Spent so far</dt>
          <dd>{money(budget.spent_amount)}</dd>
        </div>
        <div>
          <dt>Used</dt>
          <dd>{spentPercent}%</dd>
        </div>
      </dl>

      {budget.note && (
        <p className="muted small" style={{ background: 'var(--surface-alt)', padding: '6px 10px', borderRadius: '8px' }}>
          {budget.note}
        </p>
      )}

      {error && <ErrorNote message={error} />}

      <footer className="goal-actions">
        <span className="mono-tag" style={{ fontSize: '10px' }}>
          Warns at {threshold}%
        </span>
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
