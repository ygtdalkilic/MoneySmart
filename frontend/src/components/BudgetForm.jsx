import { useMemo, useState } from 'react'
import { BUDGET_CATEGORIES } from '../categories.js'
import { currentMonthKey, selectableMonths } from '../format.js'

// Used both to create a budget and to edit one in place.
// `onSubmit` should throw on failure so the form can show the error and keep
// the user's input. With no `initial`, the month defaults to this one.
//
// A budget covers a calendar month, so the form asks for a month and nothing
// else. It used to ask for a period start and a period end, which let people
// create "20 October - 18 November". Two of those for one category both
// counted as current: the budgeted limit on screen was their total, and one
// expense was measured against both.
export default function BudgetForm({ initial, startMonth, submitLabel, onSubmit, onCancel }) {
  const [values, setValues] = useState(() => ({
    category: initial?.category ?? '',
    amount: initial?.amount ?? '',
    // A new budget starts on the month the page is showing.
    month: initial?.month ?? startMonth ?? currentMonthKey(),
    alert_threshold_percent: initial?.alert_threshold_percent ?? 80,
    note: initial?.note ?? '',
  }))

  // A year either side of today, plus this budget's own month when it is
  // older than that, so editing never silently moves it.
  const ownMonth = initial?.month ?? startMonth
  const months = useMemo(() => selectableMonths(ownMonth), [ownMonth])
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
        month: values.month,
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
        <select value={values.category} onChange={set('category')} required>
          <option value="">Select category</option>
          {BUDGET_CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {category}
            </option>
          ))}
        </select>
      </label>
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
        Month
        <select value={values.month} onChange={set('month')} required>
          {months.map((month) => (
            <option key={month.key} value={month.key}>
              {month.label}
            </option>
          ))}
        </select>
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
