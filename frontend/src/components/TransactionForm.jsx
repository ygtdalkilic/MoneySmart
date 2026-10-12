import { useState } from 'react'
import {
  EXPENSE_CATEGORIES,
  INCOME_CATEGORIES,
  SAVINGS_CATEGORY,
} from '../categories.js'
import { todayIso } from '../format.js'

// Goals a new contribution can go toward. Achieved and cancelled goals are
// left out of the list; a transaction already linked to one keeps showing it.
const OPEN_GOAL_STATUSES = ['ACTIVE', 'PAUSED']

// Used both to add a transaction and to edit one in place.
// `onSubmit` should throw on failure so the form can show the error and keep
// the user's input. `goals` is the current user's saving goals.
export default function TransactionForm({
  initial,
  goals = [],
  submitLabel,
  onSubmit,
  onCancel,
}) {
  const [values, setValues] = useState(() => ({
    type: initial?.type ?? 'EXPENSE',
    amount: initial?.amount ?? '',
    category: initial?.category ?? '',
    occurred_on: initial?.occurred_on ?? todayIso(),
    payment_method: initial?.payment_method ?? '',
    note: initial?.note ?? '',
    savings_goal_id: initial?.savings_goal_id ?? '',
  }))
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  const set = (field) => (e) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  // Only expenses can go toward a goal (the API enforces the same rule), so
  // switching to income clears any goal that was picked.
  function changeType(e) {
    const type = e.target.value

    setValues((v) => ({
      ...v,
      type,
      category: '',
      savings_goal_id: type === 'EXPENSE' ? v.savings_goal_id : '',
    }))
  }

  // Picking a goal fills in the Savings category if none was typed yet, so
  // the contribution doesn't count against a spending budget.
  function changeGoal(e) {
    const goalId = e.target.value
    setValues((v) => ({
      ...v,
      savings_goal_id: goalId,
      category: goalId && !v.category.trim() ? SAVINGS_CATEGORY : v.category,
    }))
  }

  const goalOptions = goals.filter(
    (g) =>
      OPEN_GOAL_STATUSES.includes(g.status) || g.id === values.savings_goal_id,
  )

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      await onSubmit({
        type: values.type,
        amount: values.amount,
        category: values.category.trim(),
        occurred_on: values.occurred_on,
        payment_method: values.payment_method.trim() || null,
        note: values.note.trim() || null,
        savings_goal_id: values.savings_goal_id || null,
      })
      if (!initial) {
        setValues((v) => ({
          ...v,
          amount: '',
          note: '',
          savings_goal_id: '',
        }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const isExpense = values.type === 'EXPENSE'
  const suggestions = isExpense
    ? [...EXPENSE_CATEGORIES, SAVINGS_CATEGORY]
    : INCOME_CATEGORIES

  return (
    <form className="goal-form" onSubmit={handleSubmit}>
      <label>
        Type
        <select value={values.type} onChange={changeType}>
          <option value="EXPENSE">Expense</option>
          <option value="INCOME">Income</option>
        </select>
      </label>
      <label>
        Amount
        <input
          type="number"
          value={values.amount}
          onChange={set('amount')}
          min="0.01"
          step="0.01"
          placeholder="25.00"
          required
        />
      </label>
      <label>
        Category
        <select
          value={values.category}
          onChange={set('category')}
          required
        >
          <option value="">Select category</option>

          {suggestions.map((category) => (
            <option key={category} value={category}>
              {category}
            </option>
          ))}
        </select>
      </label>
      <datalist id={categoriesId}>
        {suggestions.map((c) => (
          <option key={c} value={c} />
        ))}
      </datalist>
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
          Payment method <span className="muted">(optional)</span>
        </span>
        <input
          value={values.payment_method}
          onChange={set('payment_method')}
          maxLength={30}
          placeholder="Debit"
        />
      </label>
      <label>
        <span>
          Note <span className="muted">(optional)</span>
        </span>
        <input
          value={values.note}
          onChange={set('note')}
          maxLength={255}
          placeholder="Lunch with team"
        />
      </label>

      {isExpense && (
        <label className="span-all">
          <span>
            Put toward a saving goal <span className="muted">(optional)</span>
          </span>
          <select value={values.savings_goal_id} onChange={changeGoal}>
            <option value="">No goal</option>
            {goalOptions.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
                {g.status !== 'ACTIVE' ? ` (${g.status.toLowerCase()})` : ''}
              </option>
            ))}
          </select>
        </label>
      )}

      {error && <p className="error span-all">{error}</p>}

      <div className="form-actions span-all">
        {onCancel && (
          <button type="button" className="ghost" onClick={onCancel}>
            Cancel
          </button>
        )}
        <button type="submit" disabled={saving}>
          {saving ? 'Saving…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
