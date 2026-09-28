import { useId, useState } from 'react'
import { currentMonthRange } from '../format.js'

// Suggestions only: the backend accepts any category, and a budget matches
// expenses whose transaction category is exactly the same text.
const COMMON_CATEGORIES = [
  'Groceries',
  'Dining',
  'Transport',
  'Entertainment',
  'Utilities',
  'Rent',
  'Shopping',
  'Health',
]

// Used both to create a budget and to edit one in place.
// `onSubmit` should throw on failure so the form can show the error and keep
// the user's input. With no `initial`, the period defaults to this month.
export default function BudgetForm({ initial, submitLabel, onSubmit, onCancel }) {
  const [values, setValues] = useState(() => {
    const month = currentMonthRange()
    return {
      category: initial?.category ?? '',
      amount: initial?.amount ?? '',
      period_start: initial?.period_start ?? month.start,
      period_end: initial?.period_end ?? month.end,
      alert_threshold_percent: initial?.alert_threshold_percent ?? 80,
      note: initial?.note ?? '',
    }
  })
  const categoriesId = useId()
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  const set = (field) => (e) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      await onSubmit({
        category: values.category.trim(),
        amount: values.amount,
        period_start: values.period_start,
        period_end: values.period_end,
        alert_threshold_percent: Number(values.alert_threshold_percent),
        note: values.note.trim() || null,
      })
      if (!initial) {
        setValues((v) => ({ ...v, category: '', amount: '', note: '' }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="goal-form budget-form" onSubmit={handleSubmit}>
      <label>
        Category
        <input
          value={values.category}
          onChange={set('category')}
          maxLength={50}
          list={categoriesId}
          placeholder="Groceries"
          required
        />
      </label>
      <datalist id={categoriesId}>
        {COMMON_CATEGORIES.map((c) => (
          <option key={c} value={c} />
        ))}
      </datalist>
      <label>
        Limit
        <input
          type="number"
          value={values.amount}
          onChange={set('amount')}
          min="0.01"
          step="0.01"
          placeholder="600"
          required
        />
      </label>
      <label>
        Warn at (%)
        <input
          type="number"
          value={values.alert_threshold_percent}
          onChange={set('alert_threshold_percent')}
          min="1"
          max="100"
          step="1"
          required
        />
      </label>
      <label>
        Period start
        <input
          type="date"
          value={values.period_start}
          onChange={set('period_start')}
          required
        />
      </label>
      <label>
        Period end
        <input
          type="date"
          value={values.period_end}
          onChange={set('period_end')}
          min={values.period_start || undefined}
          required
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
          placeholder="Trying to cut back"
        />
      </label>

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
