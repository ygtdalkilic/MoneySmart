import { useState } from 'react'
import {
  billStatusClass,
  billStatusLabel,
  dueText,
  frequencyLabel,
} from '../billStatus.js'
import { changedFields } from '../changes.js'
import { formatDate, money, todayIso } from '../format.js'
import { useConfirm } from '../useConfirm.jsx'
import { ErrorNote } from './AsyncState.jsx'
import CardMenu from './CardMenu.jsx'
import BillForm from './BillForm.jsx'

// One bill. The bill itself carries its last payment (last_paid_on,
// last_paid_amount, last_payment_id from the backend), so the card can say
// when it was last paid and offer to undo that payment, even after a reload.
// `onUndo(transactionId)` deletes that payment, which puts the bill back on
// the date it had.
export default function BillCard({ bill, onUpdate, onDelete, onPay, onSkip, onUndo }) {
  // 'view', 'edit' or 'pay': the card shows one thing at a time.
  const [mode, setMode] = useState('view')
  const [payment, setPayment] = useState({ paid_on: '', amount: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [confirmDialog, confirm] = useConfirm()

  const paused = bill.status === 'PAUSED'
  // A bill of type INCOME is money coming in, such as a salary: it is
  // "received", never "paid".
  const income = bill.type === 'INCOME'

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

  async function skip() {
    const sure = await confirm({
      title: `Skip this ${bill.name} payment?`,
      detail: 'The date moves to the next one and no money is recorded.',
      action: 'Skip',
    })
    if (sure) run(() => onSkip(bill.id))
  }

  async function remove() {
    const sure = await confirm({
      title: `Delete the ${bill.name} bill?`,
      detail: 'Payments already recorded stay in your transactions.',
      action: 'Delete',
      danger: true,
    })
    if (sure) run(() => onDelete(bill.id))
  }

  async function undoLastPayment() {
    const sure = await confirm({
      title: `Undo the last ${bill.name} payment?`,
      detail: `The ${money(bill.last_paid_amount)} transaction from ${formatDate(bill.last_paid_on)} is deleted and the bill goes back to the date it had.`,
      action: 'Undo payment',
    })
    if (sure) run(() => onUndo(bill.last_payment_id))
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
      {confirmDialog}
      <header className="goal-head">
        <div>
          <h3 style={{ fontSize: '16px' }}>{bill.name}</h3>
          <span className="card-caption">
            {bill.category} · {frequencyLabel(bill.frequency)}
          </span>
        </div>
        <span className={`badge ${billStatusClass(bill.status)}`}>
          {billStatusLabel(bill.status)}
        </span>
      </header>

      <p className="bill-amount">
        {income ? '+' : ''}
        {money(bill.amount)}
      </p>

      <p className="bill-due">
        {paused ? 'Next ' : `${dueText(bill.days_until_due, bill.type)} · `}
        {formatDate(bill.next_due_on)}
        {bill.autopay && (
          <span
            className="badge badge-active bill-autopay"
            title="Your bank pays this by itself. Confirm it here once it has gone through."
          >
            Autopay
          </span>
        )}
      </p>

      {bill.last_payment_id && (
        <p className="bill-paid-note">
          Last {income ? 'received' : 'paid'} {formatDate(bill.last_paid_on)} ·{' '}
          {money(bill.last_paid_amount)}
          {mode === 'view' && (
            <button
              type="button"
              className="link-button"
              onClick={undoLastPayment}
              disabled={busy}
            >
              Undo
            </button>
          )}
        </p>
      )}

      {bill.note && <p className="card-note">{bill.note}</p>}

      {mode === 'pay' && (
        <form className="bill-pay-form" onSubmit={confirmPayment}>
          <label>
            {income ? 'Received on' : 'Paid on'}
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
              inputMode="decimal"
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
              {busy ? 'Saving…' : income ? 'Confirm' : 'Confirm payment'}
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
                {income ? 'Mark received' : 'Mark paid'}
              </button>
              <button type="button" className="ghost" onClick={skip} disabled={busy}>
                Skip
              </button>
            </>
          )}
          {paused && (
            <button
              type="button"
              onClick={() => run(() => onUpdate(bill.id, { active: true }))}
              disabled={busy}
            >
              Resume
            </button>
          )}
          <CardMenu
            label={`More actions for ${bill.name}`}
            disabled={busy}
            items={[
              !paused && {
                label: 'Pause',
                onSelect: () => run(() => onUpdate(bill.id, { active: false })),
              },
              { label: 'Edit', onSelect: () => setMode('edit') },
              { label: 'Delete', onSelect: remove, danger: true },
            ].filter(Boolean)}
          />
        </footer>
      )}
    </article>
  )
}
