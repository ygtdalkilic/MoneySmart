import { useState } from 'react'
import { changedFields } from '../changes.js'
import { formatDate, money } from '../format.js'
import { IconEdit, IconTrash } from './Icons.jsx'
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

export default function TransactionRow({ transaction, goals, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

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
      <tr>
        <td colSpan={7} style={{ padding: '16px', background: 'var(--surface-alt)' }}>
          <header className="goal-head" style={{ marginBottom: '12px' }}>
            <h3 style={{ fontSize: '15px' }}>Edit transaction</h3>
          </header>
          <TransactionForm
            initial={transaction}
            goals={goals}
            submitLabel="Save changes"
            onSubmit={saveEdit}
            onCancel={() => setEditing(false)}
          />
        </td>
      </tr>
    )
  }

  return (
    <tr>
      <td className="ledger-table-date">{formatDate(transaction.occurred_on)}</td>
      <td>
        <div className="ledger-table-category">
          <div
            className={`activity-icon ${tone}`}
            style={{ width: '28px', height: '28px', fontSize: '10px' }}
          >
            {monogram}
          </div>
          <div>
            <span style={{ fontWeight: 600, color: 'var(--text-h)' }}>
              {transaction.category}
            </span>
            {transaction.note && (
              <span className="muted small" style={{ display: 'block', fontSize: '11.5px' }}>
                {transaction.note}
              </span>
            )}
          </div>
        </div>
      </td>
      <td>
        <span className={`badge ${isIncome ? 'badge-ok' : 'badge-warning'}`}>
          {isIncome ? 'Income' : 'Expense'}
        </span>
      </td>
      <td>
        <span className="muted small">{transaction.payment_method || '—'}</span>
      </td>
      <td>
        {goal ? (
          <span className="badge" style={{ background: 'var(--surface-alt)', color: 'var(--text-h)' }}>
            {goal.name}
          </span>
        ) : (
          <span className="muted small">—</span>
        )}
      </td>
      <td style={{ textAlign: 'right' }}>
        <span className={`ledger-table-amount ${isIncome ? 'positive' : 'negative'}`}>
          {isIncome ? '+' : '−'}{money(transaction.amount)}
        </span>
      </td>
      <td style={{ textAlign: 'right' }}>
        <div className="ledger-table-actions">
          <button
            type="button"
            className="ghost small"
            onClick={() => setEditing(true)}
            disabled={busy}
            title="Edit transaction"
            style={{ padding: '4px 8px' }}
          >
            <IconEdit size={13} />
          </button>
          <button
            type="button"
            className="danger small"
            onClick={remove}
            disabled={busy}
            title="Delete transaction"
            style={{ padding: '4px 8px' }}
          >
            <IconTrash size={13} />
          </button>
        </div>
        {error && <ErrorNote message={error} />}
      </td>
    </tr>
  )
}
