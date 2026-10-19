import { useState } from 'react'
import { changedFields } from '../changes.js'
import { formatDate, money } from '../format.js'
import TransactionForm from './TransactionForm.jsx'
import { ErrorNote } from './AsyncState.jsx'

function getToneForCategory(type, category) {
  if (type === 'INCOME') return 'lime'
  const cat = (category || '').toLowerCase()
  if (cat.includes('food') || cat.includes('dining') || cat.includes('grocer')) return 'coral'
  if (cat.includes('transport') || cat.includes('travel') || cat.includes('fuel')) return 'sky'
  if (cat.includes('rent') || cat.includes('util') || cat.includes('bill')) return 'ink'
  return 'sand'
}

function getMonogram(name) {
  if (!name) return 'TX'
  const words = name.trim().split(/\s+/)
  if (words.length >= 2) {
    return (words[0][0] + words[1][0]).toUpperCase()
  }
  return words[0].slice(0, 2).toUpperCase()
}

export default function TransactionCard({ transaction, goals, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const isIncome = transaction.type === 'INCOME'
  const goal = goals.find((g) => g.id === transaction.savings_goal_id)
  const tone = getToneForCategory(transaction.type, transaction.category)
  const monogram = getMonogram(transaction.category)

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
        <header className="goal-head">
          <h3>Edit transaction</h3>
        </header>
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
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div className={`activity-icon ${tone}`} style={{ width: '32px', height: '32px', fontSize: '10px' }}>
            {monogram}
          </div>
          <div>
            <h3 style={{ fontSize: '15px', lineHeight: 1.2 }}>{transaction.category}</h3>
            <span className="muted small" style={{ fontSize: '11.5px' }}>{formatDate(transaction.occurred_on)}</span>
          </div>
        </div>
        <span className={`badge ${isIncome ? 'badge-ok' : 'badge-warning'}`}>
          {isIncome ? 'Income' : 'Expense'}
        </span>
      </header>

      <div style={{ margin: '4px 0' }}>
        <p style={{
          fontFamily: 'var(--mono)',
          fontSize: '22px',
          fontWeight: 700,
          color: isIncome ? 'var(--ok)' : 'var(--text-h)',
          letterSpacing: '-0.03em',
        }}>
          {isIncome ? '+' : '−'}{money(transaction.amount)}
        </p>
      </div>

      <dl className="goal-stats">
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

      {transaction.note && (
        <p className="muted small" style={{ background: 'var(--surface-alt)', padding: '6px 10px', borderRadius: '8px' }}>
          {transaction.note}
        </p>
      )}

      {error && <ErrorNote message={error} />}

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
