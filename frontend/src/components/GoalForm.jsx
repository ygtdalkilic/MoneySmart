import { useState } from 'react'
import { tomorrowIso } from '../format.js'

const EMPTY = { name: '', target_amount: '', target_date: '', note: '' }

// Used both to create a goal and to edit one in place.
// `onSubmit` receives only the fields the backend accepts, and should throw
// on failure so the form can show the error and keep the user's input.
export default function GoalForm({
  initial = EMPTY,
  submitLabel,
  onSubmit,
  onCancel,
}) {
  const [values, setValues] = useState({
    name: initial.name ?? '',
    target_amount: initial.target_amount ?? '',
    target_date: initial.target_date?.slice(0, 10) ?? '',
    note: initial.note ?? '',
  })
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  // Only require a future date once the user picks one. An existing goal can
  // already be past its target date, and that must not block other edits.
  const initialDate = initial.target_date?.slice(0, 10) ?? ''
  const dateChanged = values.target_date !== initialDate

  const set = (field) => (e) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      await onSubmit({
        name: values.name.trim(),
        target_amount: values.target_amount,
        target_date: values.target_date,
        note: values.note.trim() || null,
      })
      if (initial === EMPTY) setValues(EMPTY)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="goal-form" onSubmit={handleSubmit}>
      <label>
        Name
        <input
          value={values.name}
          onChange={set('name')}
          maxLength={100}
          placeholder="Emergency Fund"
          required
        />
      </label>
      <label>
        Target amount
        <input
          type="number"
          value={values.target_amount}
          onChange={set('target_amount')}
          min="0.01"
          step="0.01"
          placeholder="5000"
          required
        />
      </label>
      <label>
        Target date
        <input
          type="date"
          value={values.target_date}
          onChange={set('target_date')}
          min={dateChanged ? tomorrowIso() : undefined}
          required
        />
      </label>
      <label className="span-all">
        <span>
          Note <span className="muted">(optional)</span>
        </span>
        <input
          value={values.note}
          onChange={set('note')}
          maxLength={255}
          placeholder="Three months of expenses"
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
