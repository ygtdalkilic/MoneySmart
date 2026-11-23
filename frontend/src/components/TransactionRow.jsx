import { useState } from 'react'
import { SAVINGS_CATEGORY, categoryColor } from '../categories.js'
import { changedFields } from '../changes.js'
import { money } from '../format.js'
import { useConfirm } from '../useConfirm.jsx'
import { ErrorNote } from './AsyncState.jsx'
import Dialog from './Dialog.jsx'
import { IconEdit, IconTrash } from './Icons.jsx'
import TransactionForm from './TransactionForm.jsx'

// One transaction in the list. One layout for every screen size: a coloured
// dot, what it was, and the amount, with the details on a second line. There
// is no wide table to scroll sideways on a phone.
//
// The date is not repeated on each row: the list groups rows under a heading
// per day (see TransactionsPage).
export default function TransactionRow({ transaction, goals, onUpdate, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [confirmDialog, confirm] = useConfirm()

  const t = transaction
  const isIncome = t.type === 'INCOME'
  const isSaving = t.type === 'EXPENSE' && t.category === SAVINGS_CATEGORY
  const goal = goals.find((g) => g.id === t.savings_goal_id)

  // What it was: the note when there is one ("Weekend brunch"), otherwise the
  // category. The second line carries whatever the first did not say.
  const title = t.note || t.category
  const details = [
    t.note ? t.category : null,
    goal ? `Goal: ${goal.name}` : null,
    t.payment_method,
  ].filter(Boolean)

  async function remove() {
    const sure = await confirm({
      title: `Delete this ${money(t.amount)} ${t.category} transaction?`,
      detail: t.bill_id
        ? 'It was recorded by marking a bill as paid. Deleting it also puts that bill back to unpaid.'
        : 'This cannot be undone.',
      action: 'Delete',
      danger: true,
    })
    if (!sure) return
    setError(null)
    setBusy(true)
    try {
      await onDelete(t.id)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  async function saveEdit(values) {
    const changes = changedFields(t, values, { numeric: ['amount'] })
    if (Object.keys(changes).length > 0) {
      await onUpdate(t.id, changes)
    }
    setEditing(false)
  }

  return (
    <li className="tx-row">
      {confirmDialog}
      <span className="category-dot" style={{ background: categoryColor(t.category) }} />
      <div className="tx-main">
        <p className="tx-title">{title}</p>
        {details.length > 0 && <p className="tx-meta">{details.join(' · ')}</p>}
        {error && <ErrorNote message={error} />}
      </div>
      {/* Income is +, spending is −. Money put into savings is still the
          user's money, only moved, so it gets neither sign. */}
      <p className={`tx-amount ${isIncome ? 'positive' : isSaving ? 'saved' : ''}`}>
        {isIncome ? '+' : isSaving ? '' : '−'}
        {money(t.amount)}
      </p>
      <div className="tx-actions">
        <button
          type="button"
          className="ghost icon-button"
          onClick={() => setEditing(true)}
          disabled={busy}
          aria-label={`Edit ${title}`}
          title="Edit"
        >
          <IconEdit size={15} />
        </button>
        <button
          type="button"
          className="ghost icon-button"
          onClick={remove}
          disabled={busy}
          aria-label={`Delete ${title}`}
          title="Delete"
        >
          <IconTrash size={15} />
        </button>
      </div>

      {editing && (
        <Dialog title="Edit transaction" onClose={() => setEditing(false)}>
          <TransactionForm
            initial={t}
            goals={goals}
            submitLabel="Save changes"
            onSubmit={saveEdit}
            onCancel={() => setEditing(false)}
          />
        </Dialog>
      )}
    </li>
  )
}
