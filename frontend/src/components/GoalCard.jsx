import { useState } from 'react'
import { api } from '../api.js'
import { changedFields } from '../changes.js'
import { daysUntil, formatDate, money, todayIso } from '../format.js'
import { goalStatusLabel, monthlyPlan } from '../goalStatus.js'
import { useConfirm } from '../useConfirm.jsx'
import { ErrorNote } from './AsyncState.jsx'
import CardMenu from './CardMenu.jsx'
import GoalForm from './GoalForm.jsx'
import { IconPlus } from './Icons.jsx'

// One saving goal. The card is where saving happens: "Add money" records a
// contribution right here. (It used to mean leaving this page, opening
// Transactions, adding an Expense, choosing the Savings category and picking
// the goal from a list.)
//
// `onContribute(goalId, { amount, occurred_on })` records the money;
// `onUpdate` and `onDelete` change or remove the goal.
export default function GoalCard({ goal, onUpdate, onDelete, onContribute }) {
  // 'view', 'edit' or 'add': the card shows one thing at a time.
  const [mode, setMode] = useState('view')
  const [contribution, setContribution] = useState({ amount: '', occurred_on: todayIso() })
  const [history, setHistory] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [confirmDialog, confirm] = useConfirm()

  const percent = Math.min(Number(goal.progress_percent ?? 0), 100)
  const remaining = Number(goal.remaining_amount ?? 0)
  const days = daysUntil(goal.target_date)
  const plan = monthlyPlan(remaining, days)
  const open = goal.status === 'ACTIVE' || goal.status === 'PAUSED'
  const reached = remaining <= 0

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

  function addMoney(e) {
    e.preventDefault()
    run(async () => {
      await onContribute(goal.id, contribution)
      setContribution({ amount: '', occurred_on: todayIso() })
      setHistory(null)
      setMode('view')
    })
  }

  // The last few contributions, fetched only when asked for.
  function toggleHistory() {
    if (history) {
      setHistory(null)
      return
    }
    run(async () => {
      setHistory(await api.listTransactions({ savings_goal_id: goal.id, limit: 5 }))
    })
  }

  async function remove() {
    const sure = await confirm({
      title: `Delete "${goal.name}"?`,
      detail:
        'The goal is removed. Money already recorded toward it stays in your transactions as savings.',
      action: 'Delete',
      danger: true,
    })
    if (sure) run(() => onDelete(goal.id))
  }

  async function saveEdit(values) {
    const changes = changedFields(goal, values, { numeric: ['target_amount'] })
    if (Object.keys(changes).length > 0) await onUpdate(goal.id, changes)
    setMode('view')
  }

  const setStatus = (status) => run(() => onUpdate(goal.id, { status }))

  if (mode === 'edit') {
    return (
      <article className="goal-card">
        <header className="goal-head">
          <h3>Edit goal</h3>
        </header>
        <GoalForm
          initial={goal}
          submitLabel="Save changes"
          onSubmit={saveEdit}
          onCancel={() => setMode('view')}
        />
      </article>
    )
  }

  return (
    <article className={`goal-card status-${goal.status.toLowerCase()}`}>
      {confirmDialog}
      <header className="goal-head">
        <div>
          <h3 style={{ fontSize: '16px' }}>{goal.name}</h3>
          <span className="card-caption">
            Target {money(goal.target_amount)} by {formatDate(goal.target_date)}
          </span>
        </div>
        <span className={`badge badge-${goal.status.toLowerCase()}`}>
          {goalStatusLabel(goal.status)}
        </span>
      </header>

      <p className="card-figure">
        {money(goal.saved_amount)}
        <span>saved ({percent}%)</span>
      </p>

      <div
        className="progress"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-label={`${goal.name} progress`}
      >
        <div
          className="progress-fill"
          style={{
            width: `${percent}%`,
            // Lime while saving, green once achieved, grey when on hold.
            background:
              goal.status === 'ACHIEVED'
                ? 'var(--ok)'
                : goal.status === 'ACTIVE'
                  ? 'var(--lime-bar)'
                  : 'var(--muted-light)',
          }}
        />
      </div>

      {/* One sentence saying where the goal stands and what comes next. */}
      <p className="goal-monthly-plan">
        {goal.status === 'ACHIEVED' ? (
          <>Achieved{goal.achieved_at ? ` on ${formatDate(goal.achieved_at)}` : ''}.</>
        ) : goal.status === 'CANCELLED' ? (
          <>Cancelled. Reopen it to keep saving toward it.</>
        ) : reached ? (
          <>The full target is saved. Mark it as achieved when you are ready.</>
        ) : plan ? (
          <>
            {money(remaining)} to go. Saving <strong>{money(plan.perMonth)}</strong> a month
            gets there in {plan.months} {plan.months === 1 ? 'month' : 'months'}.
          </>
        ) : (
          <>
            {money(remaining)} to go. The target date has passed; edit the goal to set a new
            one.
          </>
        )}
      </p>

      {goal.note && <p className="card-note">{goal.note}</p>}

      {mode === 'add' && (
        <form className="bill-pay-form" onSubmit={addMoney}>
          <label>
            Amount
            <input
              type="number"
              inputMode="decimal"
              value={contribution.amount}
              min="0.01"
              step="0.01"
              placeholder="0.00"
              onChange={(e) => setContribution((c) => ({ ...c, amount: e.target.value }))}
              required
              autoFocus
            />
          </label>
          <label>
            Date
            <input
              type="date"
              value={contribution.occurred_on}
              max={todayIso()}
              onChange={(e) => setContribution((c) => ({ ...c, occurred_on: e.target.value }))}
              required
            />
          </label>
          <div className="form-actions">
            <button type="button" className="ghost" onClick={() => setMode('view')} disabled={busy}>
              Cancel
            </button>
            <button type="submit" disabled={busy}>
              {busy ? 'Saving…' : 'Add to goal'}
            </button>
          </div>
        </form>
      )}

      {history && (
        <ul className="mini-list">
          {history.length === 0 && <li className="muted">Nothing added yet.</li>}
          {history.map((t) => (
            <li key={t.id}>
              <span>{formatDate(t.occurred_on)}</span>
              <strong>{money(t.amount)}</strong>
            </li>
          ))}
        </ul>
      )}

      {error && <ErrorNote message={error} />}

      {mode === 'view' && (
        <footer className="bill-actions">
          {open && !reached && (
            <button type="button" onClick={() => setMode('add')} disabled={busy}>
              <IconPlus size={14} /> Add money
            </button>
          )}
          {open && reached && (
            <button type="button" onClick={() => setStatus('ACHIEVED')} disabled={busy}>
              Mark as achieved
            </button>
          )}
          {/* A finished or cancelled goal's main action is to reopen it. */}
          {!open && (
            <button type="button" onClick={() => setStatus('ACTIVE')} disabled={busy}>
              Reopen
            </button>
          )}
          <button type="button" className="ghost" onClick={toggleHistory} disabled={busy}>
            {history ? 'Hide history' : 'History'}
          </button>
          <CardMenu
            label={`More actions for ${goal.name}`}
            disabled={busy}
            items={[
              goal.status === 'ACTIVE' && { label: 'Pause', onSelect: () => setStatus('PAUSED') },
              goal.status === 'PAUSED' && { label: 'Resume', onSelect: () => setStatus('ACTIVE') },
              goal.status !== 'CANCELLED' &&
                goal.status !== 'ACHIEVED' && {
                  label: 'Cancel goal',
                  onSelect: () => setStatus('CANCELLED'),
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
