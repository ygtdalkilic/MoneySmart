import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { money } from '../format.js'
import ImportPanel from './ImportPanel.jsx'
import Stat from './Stat.jsx'
import TransactionCard from './TransactionCard.jsx'
import TransactionForm from './TransactionForm.jsx'

const NO_FILTERS = { type: '', start_date: '', end_date: '', category: '' }

// Hands a downloaded file to the browser's normal "save" behaviour.
function saveFile({ blob, filename }) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.append(link)
  link.click()
  link.remove()
  // Revoked on the next tick, once the browser has started the download.
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

export default function TransactionsSection({ validUser }) {
  const [transactions, setTransactions] = useState([])
  const [goals, setGoals] = useState([])
  const [filters, setFilters] = useState(NO_FILTERS)
  const [loading, setLoading] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState(null)

  const latestRequest = useRef(0)

  const loadTransactions = useCallback(async () => {
    // Only the newest request may update state, so a slow response for a
    // previous user or filter can't overwrite the current one.
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setTransactions([])
      setGoals([])
      return
    }
    setLoading(true)
    try {
      // Goals are loaded alongside so the form can offer them by name and
      // each card can show which goal a contribution went to.
      const [txns, userGoals] = await Promise.all([
        api.listTransactions(filters),
        api.listGoals(),
      ])
      if (isLatest()) {
        setTransactions(txns)
        setGoals(userGoals)
      }
    } catch (err) {
      if (isLatest()) {
        setTransactions([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [validUser, filters])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch when the user or filters change
    loadTransactions()
  }, [loadTransactions])

  const setFilter = (field) => (e) =>
    setFilters((f) => ({ ...f, [field]: e.target.value }))

  // Reload after each write so the list stays in the server's order.
  async function createTransaction(values) {
    await api.createTransaction(values)
    await loadTransactions()
  }

  async function updateTransaction(id, changes) {
    await api.updateTransaction(id, changes)
    await loadTransactions()
  }

  async function deleteTransaction(id) {
    await api.deleteTransaction(id)
    await loadTransactions()
  }

  // Sends the filters the list was loaded with, so the file holds exactly
  // the transactions on screen. The button is disabled while a reload is
  // in flight, so the list and the filters can't disagree.
  async function exportTransactions() {
    setError(null)
    setExporting(true)
    try {
      saveFile(await api.exportTransactions(filters))
    } catch (err) {
      setError(err.message)
    } finally {
      setExporting(false)
    }
  }

  // Totals cover the transactions currently shown, i.e. after filtering.
  const totals = transactions.reduce(
    (acc, t) => {
      if (t.type === 'INCOME') acc.income += Number(t.amount)
      else acc.expenses += Number(t.amount)
      return acc
    },
    { income: 0, expenses: 0 },
  )
  const filtered = Object.values(filters).some(Boolean)

  return (
    <>
      <ImportPanel validUser={validUser} onImported={loadTransactions} />

      <section className="panel">
        <div className="panel-head">
          <h2>Transactions</h2>
          <div className="form-actions">
            <button
              type="button"
              className="ghost"
              onClick={exportTransactions}
              disabled={!validUser || loading || exporting || transactions.length === 0}
              title="Download the transactions shown as a CSV file"
            >
              {exporting ? 'Exporting…' : 'Export CSV'}
            </button>
            <button
              type="button"
              className="ghost"
              onClick={loadTransactions}
              disabled={!validUser || loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </div>

        <form className="goal-form" onSubmit={(e) => e.preventDefault()}>
          <label>
            Type
            <select value={filters.type} onChange={setFilter('type')}>
              <option value="">All</option>
              <option value="INCOME">Income</option>
              <option value="EXPENSE">Expense</option>
            </select>
          </label>
          <label>
            Category
            <input
              value={filters.category}
              onChange={setFilter('category')}
              placeholder="Any"
            />
          </label>
          <label>
            From
            <input
              type="date"
              value={filters.start_date}
              onChange={setFilter('start_date')}
            />
          </label>
          <label>
            To
            <input
              type="date"
              value={filters.end_date}
              onChange={setFilter('end_date')}
              min={filters.start_date || undefined}
            />
          </label>
          {filtered && (
            <div className="form-actions span-all">
              <button
                type="button"
                className="ghost"
                onClick={() => setFilters(NO_FILTERS)}
              >
                Clear filters
              </button>
            </div>
          )}
        </form>

        <div className="summary">
          <Stat label="Shown" value={transactions.length} />
          <Stat label="Income" value={money(totals.income)} />
          <Stat label="Expenses" value={money(totals.expenses)} />
          <Stat label="Net" value={money(totals.income - totals.expenses)} />
        </div>
        <p className="muted small">
          Newest first. Totals cover the transactions shown, so they follow the
          filters. Expenses put toward a saving goal count toward its progress.
        </p>

        {error && <p className="error">{error}</p>}

        {validUser && !loading && !error && transactions.length === 0 && (
          <p className="empty">
            {filtered ? 'No transactions match these filters.' : 'No transactions yet. Add one below.'}
          </p>
        )}

        <div className="goal-grid">
          {transactions.map((t) => (
            <TransactionCard
              key={t.id}
              transaction={t}
              goals={goals}
              onUpdate={updateTransaction}
              onDelete={deleteTransaction}
            />
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>New transaction</h2>
        <TransactionForm
          goals={goals}
          submitLabel="Add transaction"
          onSubmit={createTransaction}
        />
      </section>
    </>
  )
}
