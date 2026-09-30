import { useState } from 'react'
import { changedFields } from '../changes.js'
import { formatDate, money } from '../format.js'
import TransactionForm from './TransactionForm.jsx'

export default function TransactionCard({ transaction, goals, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const isIncome = transaction.type === 'INCOME'
  const goal = goals.find((g) => g.id === transaction.savings_goal_id)

  function remove() {
    if (
      window.confirm(
        `Delete this ${money(transaction.amount)} ${transaction.category} transaction?`,
      )
    ) {
      setError(null)
      setBusy(true)
      onDelete(transaction.id).catch((err) => {
        setError(err.message)
        setBusy(false)
      })
    }
  }

  async function saveEdit(values) {
    const changes = changedFields(transaction, values, { numeric: ['amount'] })
    if (Object.keys(changes).length > 0) {
      await onUpdate(transaction.id, changes)
    }
    setEditing(false)
  }

  if (editing) {
    return (
      <article className="goal-card">
        <h3>Edit transaction</h3>
        <TransactionForm
          initial={transaction}
          goals={goals}
          submitLabel="Save changes"
          onSubmit={saveEdit}
          onCancel={() => setEditing(false)}
        />
      </article>
    )
  }

  return (
    <article className="goal-card">
      <header className="goal-head">
        <h3>{transaction.category}</h3>
        <span className={`badge ${isIncome ? 'badge-ok' : 'badge-warning'}`}>
          {isIncome ? 'Income' : 'Expense'}
        </span>
      </header>

      <dl className="goal-stats">
        <div>
          <dt>Amount</dt>
          <dd className={isIncome ? undefined : 'over'}>
            {isIncome ? '+' : '−'}
            {money(transaction.amount)}
          </dd>
        </div>
        <div>
          <dt>Date</dt>
          <dd>{formatDate(transaction.occurred_on)}</dd>
        </div>
        {transaction.payment_method && (
          <div>
            <dt>Paid with</dt>
            <dd>{transaction.payment_method}</dd>
          </div>
        )}
        {transaction.savings_goal_id && (
          <div>
            <dt>Saving goal</dt>
            <dd>{goal ? goal.name : 'Linked goal'}</dd>
          </div>
        )}
      </dl>

      {transaction.note && <p className="muted goal-note">{transaction.note}</p>}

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
