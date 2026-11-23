import { useState } from 'react'
import { FREQUENCIES } from '../billStatus.js'
import { CATEGORIES_FOR_TYPE } from '../categories.js'
import { todayIso } from '../format.js'

// Used both to add a bill and to edit one in place, like BudgetForm.
// `onSubmit` should throw on failure so the form can show the error and keep
// the user's input.
//
// Pausing, paying and skipping are buttons on the card, not fields here.
export default function BillForm({ initial, submitLabel, onSubmit, onCancel }) {
  const [values, setValues] = useState(() => ({
    name: initial?.name ?? '',
    type: initial?.type ?? 'EXPENSE',
    amount: initial?.amount ?? '',
    category: initial?.category ?? '',
    frequency: initial?.frequency ?? 'MONTHLY',
    next_due_on: initial?.next_due_on?.slice(0, 10) ?? todayIso(),
    remind_days_before: initial?.remind_days_before ?? 3,
    autopay: initial?.autopay ?? false,
    note: initial?.note ?? '',
  }))
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  const set = (field) => (e) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  // The category list depends on the type, the same rule as a transaction,
  // so a category that does not fit the new type is cleared.
  function setType(e) {
    const type = e.target.value
    setValues((v) => ({
      ...v,
      type,
      category: CATEGORIES_FOR_TYPE[type].includes(v.category) ? v.category : '',
    }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      await onSubmit({
        name: values.name.trim(),
        type: values.type,
        amount: values.amount,
        category: values.category,
        frequency: values.frequency,
        next_due_on: values.next_due_on,
        remind_days_before: Number(values.remind_days_before),
        autopay: values.autopay,
        note: values.note.trim() || null,
      })
      if (!initial) {
        setValues((v) => ({ ...v, name: '', amount: '', category: '', note: '', autopay: false }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="goal-form bill-form" onSubmit={handleSubmit}>
      <label>
        Name
        <input
          value={values.name}
          onChange={set('name')}
          maxLength={100}
          placeholder="Netflix"
          required
        />
      </label>
      <label>
        Amount
        <input
          type="number"
          value={values.amount}
          onChange={set('amount')}
          min="0.01"
          step="0.01"
          placeholder="16.99"
          required
        />
      </label>
      <label>
        Type
        <select value={values.type} onChange={setType}>
          <option value="EXPENSE">Expense</option>
          <option value="INCOME">Income</option>
        </select>
      </label>
      <label>
        Category
        <select value={values.category} onChange={set('category')} required>
          <option value="">Select category</option>
          {CATEGORIES_FOR_TYPE[values.type].map((category) => (
            <option key={category} value={category}>
              {category}
            </option>
          ))}
        </select>
      </label>
      <label>
        Repeats
        <select value={values.frequency} onChange={set('frequency')}>
          {FREQUENCIES.map((f) => (
            <option key={f.value} value={f.value}>
              {f.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Next due on
        <input
          type="date"
          value={values.next_due_on}
          onChange={set('next_due_on')}
          min="1900-01-01"
          required
        />
      </label>
      <label>
        Remind me (days before)
        <input
          type="number"
          value={values.remind_days_before}
          onChange={set('remind_days_before')}
          min="0"
          max="30"
          step="1"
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
          placeholder="Family plan"
        />
      </label>
      <label className="checkbox-label">
        <input
          type="checkbox"
          checked={values.autopay}
          onChange={(e) => setValues((v) => ({ ...v, autopay: e.target.checked }))}
        />
        Paid automatically by my bank (I still confirm it here)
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
