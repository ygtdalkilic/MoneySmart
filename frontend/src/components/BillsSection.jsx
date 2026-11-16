import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { BILL_GROUPS } from '../billStatus.js'
import { todayIso } from '../format.js'
import AsyncState from './AsyncState.jsx'
import BillCard from './BillCard.jsx'
import BillForm from './BillForm.jsx'
import Stat from './Stat.jsx'

export default function BillsSection({ validUser }) {
  const [bills, setBills] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // The bill just marked paid and the date its transaction was saved on, so
  // that card can say "Saved as a transaction on ...". Kept here rather than
  // in the card: paying moves the card to another group, which gives React a
  // new card and would throw the card's own state away.
  const [lastPaid, setLastPaid] = useState(null)

  const latestRequest = useRef(0)

  const loadBills = useCallback(async () => {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setBills([])
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      // The browser's own date, so "overdue" matches the user's calendar
      // even when the server is in another time zone.
      const data = await api.listBills(todayIso())
      if (isLatest()) setBills(data)
    } catch (err) {
      if (isLatest()) {
        setBills([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [validUser])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch when the user changes
    loadBills()
  }, [loadBills])

  async function createBill(values) {
    await api.createBill(values)
    await loadBills()
  }

  async function updateBill(id, changes) {
    await api.updateBill(id, changes)
    await loadBills()
  }

  async function deleteBill(id) {
    await api.deleteBill(id)
    await loadBills()
  }

  async function payBill(id, payment) {
    const { transaction } = await api.payBill(id, payment)
    setLastPaid({ billId: id, on: transaction.occurred_on })
    await loadBills()
  }

  async function skipBill(id) {
    await api.skipBill(id)
    setLastPaid(null)
    await loadBills()
  }

  const count = (status) => bills.filter((b) => b.status === status).length
  const overdue = count('OVERDUE')
  const dueSoon = count('DUE_SOON')

  return (
    <>
      {/* The way to add something comes first, as on Budgets and Goals. */}
      <section className="panel" id="add-bill-section">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Recurring Payment</p>
            <h2>Add bill</h2>
          </div>
        </div>
        <BillForm submitLabel="Add bill" onSubmit={createBill} />
      </section>

      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">What Is Due</p>
            <h2>Bills</h2>
          </div>
          <div className="form-actions">
            <button
              type="button"
              className="ghost"
              onClick={loadBills}
              disabled={!validUser || loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </div>

        <div className="summary">
          <Stat
            label="Overdue"
            value={overdue}
            tone={overdue > 0 ? 'alert' : 'positive'}
            subtext={overdue > 0 ? 'Past their due date' : 'Nothing late'}
          />
          <Stat
            label="Due soon"
            value={dueSoon}
            tone="neutral"
            subtext="Within each bill's reminder days"
          />
          <Stat label="Bills" value={bills.length} tone="neutral" subtext="Including paused" />
        </div>
        <p className="muted small">
          Mark paid records the payment as a transaction and moves the bill to
          its next due date. Skip moves the date without recording any money.
        </p>

        <AsyncState
          loading={loading}
          error={error}
          isEmpty={bills.length === 0}
          what="bills"
          emptyMessage="No bills yet."
          emptyHint="Add your rent or a subscription to get reminders."
          onRetry={loadBills}
        >
          {/* All four groups always show, so an empty "Overdue" is visibly
              good news rather than a missing section. */}
          {BILL_GROUPS.map((group) => {
            const inGroup = bills.filter((b) => b.status === group.status)
            return (
              <div key={group.status} className="period-group">
                <h3 className="period-heading">
                  {group.title}
                  <span className="muted small">{inGroup.length}</span>
                </h3>
                {inGroup.length === 0 ? (
                  <p className="muted small">{group.none}</p>
                ) : (
                  <div className="goal-grid">
                    {inGroup.map((b) => (
                      <BillCard
                        key={b.id}
                        bill={b}
                        paidOn={lastPaid?.billId === b.id ? lastPaid.on : null}
                        onUpdate={updateBill}
                        onDelete={deleteBill}
                        onPay={payBill}
                        onSkip={skipBill}
                      />
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </AsyncState>
      </section>
    </>
  )
}
