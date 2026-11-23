import { useState } from 'react'
import {
  BUDGET_CATEGORIES,
  INCOME_CATEGORIES,
  OTHER_CATEGORY,
  PAYMENT_METHODS,
  SAVINGS_CATEGORY,
} from '../categories.js'
import { todayIso } from '../format.js'

// Goals a new contribution can go toward. Achieved and cancelled goals are
// left out of the list; a transaction already linked to one keeps showing it.
const OPEN_GOAL_STATUSES = ['ACTIVE', 'PAUSED']

// What the user is recording. The database has two types (INCOME, EXPENSE);
// money put into savings is stored as an EXPENSE in the Savings category.
// That is the right way to store it and the wrong way to ask for it: nobody
// thinks of saving as "an expense". So the form offers three kinds and turns
// "Saving" into EXPENSE + Savings when it sends.
const KINDS = [
  { value: 'EXPENSE', label: 'Expense' },
  { value: 'INCOME', label: 'Income' },
  { value: 'SAVING', label: 'Saving' },
]

const CATEGORIES_FOR_KIND = {
  EXPENSE: BUDGET_CATEGORIES,
  INCOME: [...INCOME_CATEGORIES, OTHER_CATEGORY],
}

function kindOf(transaction) {
  if (!transaction) return 'EXPENSE'
  if (transaction.type === 'INCOME') return 'INCOME'
  return transaction.category === SAVINGS_CATEGORY ? 'SAVING' : 'EXPENSE'
}

// Used both to add a transaction and to edit one.
// `onSubmit` should throw on failure so the form can show the error and keep
// the user's input. `goals` is the current user's saving goals. After adding
// (not editing), the amount and note clear and the form stays open, so
// several transactions can be entered in a row. `startKind` and
// `startGoalId` preset the form, e.g. "Add money" on a goal card.
export default function TransactionForm({
  initial,
  goals = [],
  submitLabel,
  onSubmit,
  onCancel,
  startKind,
  startGoalId,
}) {
  const [kind, setKind] = useState(() => startKind ?? kindOf(initial))
  const [values, setValues] = useState(() => ({
    amount: initial?.amount ?? '',
    category: initial?.category ?? '',
    occurred_on: initial?.occurred_on ?? todayIso(),
    payment_method: initial?.payment_method ?? '',
    note: initial?.note ?? '',
    savings_goal_id: initial?.savings_goal_id ?? startGoalId ?? '',
  }))
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  const [savedNote, setSavedNote] = useState(null)

  const set = (field) => (e) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  // The categories of one kind do not fit another, so changing kind clears
  // the category (and the goal, which only a saving has).
  function changeKind(next) {
    setKind(next)
    setValues((v) => ({ ...v, category: '', savings_goal_id: '' }))
  }

  const goalOptions = goals.filter(
    (g) =>
      OPEN_GOAL_STATUSES.includes(g.status) || g.id === values.savings_goal_id,
  )

  // A value from an import that is not on the list stays selectable, so
  // editing such a transaction does not silently change how it was paid.
  const paymentOptions =
    values.payment_method && !PAYMENT_METHODS.includes(values.payment_method)
      ? [values.payment_method, ...PAYMENT_METHODS]
      : PAYMENT_METHODS

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setSavedNote(null)
    setSaving(true)
    const saving_ = kind === 'SAVING'
    try {
      await onSubmit({
        type: kind === 'INCOME' ? 'INCOME' : 'EXPENSE',
        amount: values.amount,
        category: saving_ ? SAVINGS_CATEGORY : values.category,
        occurred_on: values.occurred_on,
        payment_method: values.payment_method || null,
        note: values.note.trim() || null,
        savings_goal_id: saving_ ? values.savings_goal_id || null : null,
      })
      if (!initial) {
        setSavedNote('Saved. Add another, or close.')
        setValues((v) => ({ ...v, amount: '', note: '' }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="goal-form" onSubmit={handleSubmit}>
      <div className="segmented span-all" role="group" aria-label="What are you recording?">
        {KINDS.map((k) => (
          <button
            key={k.value}
            type="button"
            className={`segment${kind === k.value ? ' active' : ''}`}
            aria-pressed={kind === k.value}
            onClick={() => changeKind(k.value)}
          >
            {k.label}
          </button>
        ))}
      </div>

      <label>
        Amount
        <input
          type="number"
          inputMode="decimal"
          value={values.amount}
          onChange={set('amount')}
          min="0.01"
          step="0.01"
          placeholder="0.00"
          required
          autoFocus
        />
      </label>

      {kind === 'SAVING' ? (
        <label>
          <span>
            Saving goal <span className="muted">(optional)</span>
          </span>
          <select value={values.savings_goal_id} onChange={set('savings_goal_id')}>
            <option value="">No goal, just savings</option>
            {goalOptions.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
                {g.status !== 'ACTIVE' ? ` (${g.status.toLowerCase()})` : ''}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <label>
          Category
          <select value={values.category} onChange={set('category')} required>
            <option value="">Select category</option>
            {CATEGORIES_FOR_KIND[kind].map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </label>
      )}

      <label>
        Date
        <input
          type="date"
          value={values.occurred_on}
          onChange={set('occurred_on')}
          max={todayIso()}
          required
        />
      </label>
      <label>
        <span>
          Paid with <span className="muted">(optional)</span>
        </span>
        <select value={values.payment_method} onChange={set('payment_method')}>
          <option value="">Not set</option>
          {paymentOptions.map((method) => (
            <option key={method} value={method}>
              {method}
            </option>
          ))}
        </select>
      </label>
      <label className="span-all">
        <span>
          Note <span className="muted">(optional)</span>
        </span>
        <input
          value={values.note}
          onChange={set('note')}
          maxLength={255}
          placeholder={kind === 'INCOME' ? 'November pay' : 'Lunch with team'}
        />
      </label>

      {error && <p className="error span-all">{error}</p>}
      {savedNote && !error && (
        <p className="notice span-all" role="status">
          {savedNote}
        </p>
      )}

      <div className="form-actions span-all">
        {onCancel && (
          <button type="button" className="ghost" onClick={onCancel}>
            {savedNote ? 'Close' : 'Cancel'}
          </button>
        )}
        <button type="submit" disabled={saving}>
          {saving ? 'Saving…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
