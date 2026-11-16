import { useState } from 'react'
import {
  billStatusClass,
  billStatusLabel,
  dueText,
  frequencyLabel,
} from '../billStatus.js'
import { changedFields } from '../changes.js'
import { formatDate, money, todayIso } from '../format.js'
import BillForm from './BillForm.jsx'
import { ErrorNote } from './AsyncState.jsx'

// One bill. `paidOn` is set right after this bill was marked paid, so the
// card can say where the money went; the section keeps it, because paying
// moves the card to another group and a card's own state would be lost.
export default function BillCard({ bill, paidOn, onUpdate, onDelete, onPay, onSkip }) {
  // 'view', 'edit' or 'pay': the card shows one thing at a time.
  const [mode, setMode] = useState('view')
  const [payment, setPayment] = useState({ paid_on: '', amount: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const paused = bill.status === 'PAUSED'

  async function run(action) {
    setError(null)
    setBusy(true)
    try {
      await action()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function startPaying() {
    // Defaults: paid today, for the bill's own amount. Both can be changed,
    // for a bill paid a day late or a price that changed this month.
    setPayment({ paid_on: todayIso(), amount: bill.amount })
    setError(null)
    setMode('pay')
  }

  function confirmPayment(e) {
    e.preventDefault()
    run(async () => {
      await onPay(bill.id, payment)
      setMode('view')
    })
  }

  function skip() {
    if (window.confirm(`Skip this ${bill.name} payment? No money is recorded.`)) {
      run(() => onSkip(bill.id))
    }
  }

  function remove() {
    if (
      window.confirm(
        `Delete the ${bill.name} bill? Payments already recorded are kept.`,
      )
    ) {
      run(() => onDelete(bill.id))
    }
  }

  async function saveEdit(values) {
    const changes = changedFields(bill, values, {
      numeric: ['amount', 'remind_days_before'],
    })
    if (Object.keys(changes).length > 0) await onUpdate(bill.id, changes)
    setMode('view')
  }

  if (mode === 'edit') {
    return (
      <article className="goal-card">
        <header className="goal-head">
          <h3>Edit bill</h3>
        </header>
        <BillForm
          initial={bill}
          submitLabel="Save changes"
          onSubmit={saveEdit}
          onCancel={() => setMode('view')}
        />
      </article>
    )
  }

  return (
    <article className={`goal-card bill-card bill-${bill.status.toLowerCase()}`}>
      <header className="goal-head">
        <div>
          <h3 style={{ fontSize: '16px' }}>{bill.name}</h3>
          <span className="mono-tag" style={{ fontSize: '11px' }}>
            {bill.category} · {frequencyLabel(bill.frequency)}
          </span>
        </div>
        <span className={`badge ${billStatusClass(bill.status)}`}>
          {billStatusLabel(bill.status)}
        </span>
      </header>

      <p className="bill-amount">
        {bill.type === 'INCOME' ? '+' : ''}
        {money(bill.amount)}
      </p>

      <p className="bill-due">
        {paused ? 'Next due ' : `${dueText(bill.days_until_due)} · `}
        {formatDate(bill.next_due_on)}
        {bill.autopay && <span className="badge badge-active bill-autopay">Autopay</span>}
      </p>

      {paidOn && (
        <p className="bill-paid-note" role="status">
          Saved as a transaction on {formatDate(paidOn)}.
        </p>
      )}

      {bill.note && <p className="card-note">{bill.note}</p>}

      {mode === 'pay' && (
        <form className="bill-pay-form" onSubmit={confirmPayment}>
          <label>
            Paid on
            <input
              type="date"
              value={payment.paid_on}
              max={todayIso()}
              onChange={(e) => setPayment((p) => ({ ...p, paid_on: e.target.value }))}
              required
            />
          </label>
          <label>
            Amount
            <input
              type="number"
              value={payment.amount}
              min="0.01"
              step="0.01"
              onChange={(e) => setPayment((p) => ({ ...p, amount: e.target.value }))}
              required
            />
          </label>
          <div className="form-actions">
            <button type="button" className="ghost" onClick={() => setMode('view')} disabled={busy}>
              Cancel
            </button>
            <button type="submit" disabled={busy}>
              {busy ? 'Saving…' : 'Confirm payment'}
            </button>
          </div>
        </form>
      )}

      {error && <ErrorNote message={error} />}

      {mode === 'view' && (
        <footer className="bill-actions">
          {!paused && (
            <>
              <button type="button" onClick={startPaying} disabled={busy}>
                Mark paid
              </button>
              <button type="button" className="ghost" onClick={skip} disabled={busy}>
                Skip
              </button>
            </>
          )}
          <button
            type="button"
            className="ghost"
            onClick={() => run(() => onUpdate(bill.id, { active: paused }))}
            disabled={busy}
          >
            {paused ? 'Resume' : 'Pause'}
          </button>
          <button type="button" className="ghost" onClick={() => setMode('edit')} disabled={busy}>
            Edit
          </button>
          <button type="button" className="danger" onClick={remove} disabled={busy}>
            Delete
          </button>
        </footer>
      )}
    </article>
  )
}
