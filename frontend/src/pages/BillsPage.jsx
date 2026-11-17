import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { api } from '../api.js'
import { BILL_GROUPS } from '../billStatus.js'
import AsyncState from '../components/AsyncState.jsx'
import BillCard from '../components/BillCard.jsx'
import BillForm from '../components/BillForm.jsx'
import { IconPlus } from '../components/Icons.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Stat from '../components/Stat.jsx'
import { dueThisMonth } from '../dashboardMetrics.js'
import { useData, useLoad } from '../data.js'
import { currentMonthKey, money, monthRange, todayIso } from '../format.js'

export default function BillsPage() {
  const { changed } = useData()
  const [params] = useSearchParams()
  const [showForm, setShowForm] = useState(params.get('add') === '1')

  // The browser's own date decides what is overdue, so a bill does not
  // become "late" at 7 pm because the server's clock is in another timezone.
  const today = todayIso()
  const { data, loading, error, reload } = useLoad(() => api.listBills(today), [today])
  const bills = data ?? []

  async function createBill(values) {
    await api.createBill(values)
    setShowForm(false)
    changed()
  }

  async function updateBill(id, changes) {
    await api.updateBill(id, changes)
    changed()
  }

  async function deleteBill(id) {
    await api.deleteBill(id)
    changed()
  }

  async function payBill(id, payment) {
    await api.payBill(id, payment)
    changed()
  }

  async function skipBill(id) {
    await api.skipBill(id)
    changed()
  }

  // Undoing a payment is deleting its transaction: the backend then puts
  // the bill back on the date that payment covered.
  async function undoPayment(transactionId) {
    await api.deleteTransaction(transactionId)
    changed()
  }

  const count = (status) => bills.filter((b) => b.status === status).length
  const overdue = count('OVERDUE')
  const dueSoon = count('DUE_SOON')
  const stillToPay = dueThisMonth(bills, monthRange(currentMonthKey()).end)

  return (
    <>
      <PageHeader
        title="Bills"
        description="Rent, subscriptions and other payments that repeat. Mark one paid and it is recorded as a transaction."
        action={
          <button
            type="button"
            className={showForm ? 'ghost' : ''}
            onClick={() => setShowForm(!showForm)}
          >
            {showForm ? 'Close' : <><IconPlus size={15} /> Add bill</>}
          </button>
        }
      />

      {showForm && (
        <section className="panel">
          <div className="panel-head">
            <h2>Add bill</h2>
          </div>
          <BillForm submitLabel="Add bill" onSubmit={createBill} />
        </section>
      )}

      <section className="panel">
        {bills.length > 0 && (
          <div className="summary">
            <Stat
              label="Overdue"
              value={overdue}
              tone={overdue > 0 ? 'alert' : 'positive'}
              subtext={overdue > 0 ? 'Past their due date' : 'Nothing late'}
            />
            <Stat label="Due soon" value={dueSoon} subtext="Within each bill's reminder days" />
            <Stat
              label="Still to pay this month"
              value={money(stillToPay)}
              subtext="Overdue bills included"
            />
            <Stat label="Bills" value={bills.length} subtext="Including paused" />
          </div>
        )}

        <AsyncState
          loading={loading && !data}
          error={error}
          isEmpty={bills.length === 0}
          what="bills"
          emptyMessage="No bills yet."
          emptyHint="Add your rent or a subscription to be reminded before it is due."
          emptyAction={
            !showForm && (
              <button type="button" className="small" onClick={() => setShowForm(true)}>
                <IconPlus size={13} /> Add bill
              </button>
            )
          }
          onRetry={reload}
        >
          {/* What needs doing first is at the top. A group with nothing in
              it is one quiet line, not an empty box. */}
          {BILL_GROUPS.map((group) => {
            const inGroup = bills.filter((b) => b.status === group.status)
            // Paused is only worth a heading when something is paused.
            if (inGroup.length === 0 && group.status === 'PAUSED') return null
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
                        onUpdate={updateBill}
                        onDelete={deleteBill}
                        onPay={payBill}
                        onSkip={skipBill}
                        onUndo={undoPayment}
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
