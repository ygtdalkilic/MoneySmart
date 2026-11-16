import { useState } from 'react'
import { Link } from 'react-router'
import { alertClass, alertLabel } from '../budgetAlerts.js'
import { changedFields } from '../changes.js'
import { categoryColor } from '../categories.js'
import { money, monthRange } from '../format.js'
import { useConfirm } from '../useConfirm.jsx'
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

  const [confirmDialog, confirm] = useConfirm()

  async function remove() {
    const sure = await confirm({
      title: `Delete the ${budget.category} budget?`,
      detail: 'Only the limit is removed. The expenses it measured are kept.',
      action: 'Delete',
      danger: true,
    })
    if (!sure) return
    setError(null)
    setBusy(true)
    try {
      await onDelete(budget.id)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  // The expenses this budget counts: same category, inside its month.
  const { start, end } = monthRange(budget.month)
  const expensesLink = `/transactions?${new URLSearchParams({
    category: budget.category,
    start_date: start,
    end_date: end,
  })}`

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
      {confirmDialog}
      <header className="goal-head">
        <div>
          <h3 style={{ fontSize: '16px' }}>
            <span
              className="category-dot"
              style={{ background: categoryColor(budget.category), marginRight: '8px' }}
            />
            {budget.category}
          </h3>
          <span className="mono-tag" style={{ fontSize: '11px' }}>
            Limit {money(budget.amount)} · warns at {threshold}%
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
        <p className="card-note">
          {budget.note}
        </p>
      )}

      {error && <ErrorNote message={error} />}

      <footer className="bill-actions">
        <Link to={expensesLink} className="button ghost" title="See the expenses this budget counts">
          Expenses
        </Link>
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
