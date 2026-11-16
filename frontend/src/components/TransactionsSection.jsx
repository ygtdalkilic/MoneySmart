import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api.js'
import {
  IconArrowDownLeft,
  IconArrowUpRight,
  IconChevronDown,
  IconChevronUp,
  IconDownload,
  IconGrid,
  IconLayers,
  IconList,
  IconTrash,
  IconUpload,
} from './Icons.jsx'
import { ALL_CATEGORIES, CATEGORIES_FOR_TYPE } from '../categories.js'
import { formatDate, money } from '../format.js'
import { groupByCategory } from '../transactionGroups.js'
import AsyncState, { ErrorNote } from './AsyncState.jsx'
import ImportPanel from './ImportPanel.jsx'
import Stat from './Stat.jsx'
import TransactionCard from './TransactionCard.jsx'
import TransactionForm from './TransactionForm.jsx'
import TransactionRow from './TransactionRow.jsx'

// q is the search text (MS-100). It lives with the other filters so the list
// and the export always send the same question.
const NO_FILTERS = { type: '', start_date: '', end_date: '', category: '', q: '' }

// Rows per page. The backend's default is also 50; it is sent anyway so the
// "was that the last page?" check below never depends on a hidden default.
const PAGE_SIZE = 50

// How long typing must pause before the search runs, so typing "uber" asks
// the backend once instead of four times.
const SEARCH_DELAY_MS = 300

function getToneForCategory(type, category) {
  if (type === 'INCOME') return 'lime'
  const cat = (category || '').toLowerCase()
  if (cat.includes('food') || cat.includes('dining') || cat.includes('grocer')) return 'coral'
  if (cat.includes('transport') || cat.includes('travel') || cat.includes('fuel')) return 'sky'
  if (cat.includes('rent') || cat.includes('util') || cat.includes('bill')) return 'ink'
  return 'sand'
}

function getMonogram(name) {
  if (!name) return 'TX'
  const words = name.trim().split(/\s+/)
  if (words.length >= 2) {
    return (words[0][0] + words[1][0]).toUpperCase()
  }
  return words[0].slice(0, 2).toUpperCase()
}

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

function CategoryGroupItem({ group, totalExpenses, onDelete }) {
  const [expanded, setExpanded] = useState(false)
  // A failed delete is shown here, as the List and Cards views already do;
  // before, the error was swallowed and nothing happened on screen.
  const [deleteError, setDeleteError] = useState(null)
  const isIncome = group.type === 'INCOME'
  const share = totalExpenses > 0 && !isIncome
    ? Math.min(100, Math.round((group.total / totalExpenses) * 100))
    : null
  const tone = getToneForCategory(group.type, group.name)
  const monogram = getMonogram(group.name)

  return (
    <div className="category-group-card">
      <div
        className="category-group-header"
        onClick={() => setExpanded(!expanded)}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            setExpanded(!expanded)
          }
        }}
      >
        <div className="category-group-title">
          <div
            className={`activity-icon ${tone}`}
            style={{ width: '32px', height: '32px', fontSize: '11px' }}
          >
            {monogram}
          </div>
          <div>
            <h3>{group.name}</h3>
            {share !== null && (
              <span className="muted small">{share}% of total expenses</span>
            )}
          </div>
          <span className="category-count-badge">
            {group.transactions.length}{' '}
            {group.transactions.length === 1 ? 'item' : 'items'}
          </span>
        </div>

        <div className="category-group-meta">
          <span
            className={`category-group-total ${isIncome ? 'positive' : ''}`}
          >
            {isIncome ? '+' : '−'}{money(group.total)}
          </span>
          {expanded ? <IconChevronUp size={16} /> : <IconChevronDown size={16} />}
        </div>
      </div>

      {share !== null && (
        <div className="category-group-progress">
          <div
            className="category-group-progress-fill"
            style={{ width: `${share}%` }}
          />
        </div>
      )}

      {expanded && (
        <div className="category-group-items">
          {group.transactions.map((t) => (
            <div key={t.id} className="category-group-item">
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <span className="ledger-table-date">
                  {formatDate(t.occurred_on)}
                </span>
                <div>
                  <span style={{ fontWeight: 500, color: 'var(--text-h)' }}>
                    {t.note || t.category}
                  </span>
                  {t.payment_method && (
                    <span className="muted small" style={{ marginLeft: '8px' }}>
                      ({t.payment_method})
                    </span>
                  )}
                </div>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <span
                  className={`ledger-table-amount ${
                    t.type === 'INCOME' ? 'positive' : 'negative'
                  }`}
                >
                  {t.type === 'INCOME' ? '+' : '−'}{money(t.amount)}
                </span>
                <button
                  type="button"
                  className="ghost small"
                  style={{ padding: '3px 8px', fontSize: '11.5px' }}
                  onClick={(e) => {
                    e.stopPropagation()
                    if (
                      window.confirm(
                        `Delete ${money(t.amount)} ${t.category}?`,
                      )
                    ) {
                      setDeleteError(null)
                      onDelete(t.id).catch((err) => setDeleteError(err.message))
                    }
                  }}
                  title="Delete transaction"
                >
                  <IconTrash size={12} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {deleteError && <ErrorNote message={deleteError} />}
    </div>
  )
}

export default function TransactionsSection({ validUser }) {
  const [transactions, setTransactions] = useState([])
  const [goals, setGoals] = useState([])
  const [filters, setFilters] = useState(NO_FILTERS)
  // What is in the search box right now; copied into filters.q once typing
  // pauses (see the effect below).
  const [searchText, setSearchText] = useState('')
  // True while the last page came back full, so there may be more to load.
  // There is no total count, so a full page is the only signal.
  const [hasMore, setHasMore] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState(null)
  const [showImport, setShowImport] = useState(false)
  const [viewMode, setViewMode] = useState('table') // 'table' | 'category' | 'grid'

  const latestRequest = useRef(0)

  const loadTransactions = useCallback(async () => {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    setLoadingMore(false)
    if (!validUser) {
      setTransactions([])
      setGoals([])
      setHasMore(false)
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      // Always starts again from the first page: new filters, a new search
      // or a change to a row can move rows between pages.
      const [txns, userGoals] = await Promise.all([
        api.listTransactions({ ...filters, limit: PAGE_SIZE }),
        api.listGoals(),
      ])
      if (isLatest()) {
        setTransactions(txns)
        setHasMore(txns.length === PAGE_SIZE)
        setGoals(userGoals)
      }
    } catch (err) {
      if (isLatest()) {
        setTransactions([])
        setHasMore(false)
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

  // Load more: asks for the next page (skipping the rows already shown) and
  // adds it under them.
  async function loadMore() {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    setLoadingMore(true)
    try {
      const page = await api.listTransactions({
        ...filters,
        limit: PAGE_SIZE,
        offset: transactions.length,
      })
      if (isLatest()) {
        setTransactions((rows) => [...rows, ...page])
        setHasMore(page.length === PAGE_SIZE)
      }
    } catch (err) {
      if (isLatest()) setError(err.message)
    } finally {
      if (isLatest()) setLoadingMore(false)
    }
  }

  // Runs the search once typing has paused for SEARCH_DELAY_MS. Every key
  // press cancels the previous timer, so only the last one counts.
  useEffect(() => {
    const timer = setTimeout(() => {
      const q = searchText.trim()
      // Returning the same object leaves the list alone when only spaces
      // were added, instead of fetching it again.
      setFilters((f) => (f.q === q ? f : { ...f, q }))
    }, SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [searchText])

  function clearFilters() {
    setSearchText('')
    setFilters(NO_FILTERS)
  }

  const setFilter = (field) => (e) =>
    setFilters((f) => ({ ...f, [field]: e.target.value }))

  // The category dropdown offers what fits the chosen type, and changing the
  // type drops a category that no longer fits, so the list never silently
  // filters down to nothing.
  const categoryOptions = filters.type
    ? CATEGORIES_FOR_TYPE[filters.type]
    : ALL_CATEGORIES

  function setTypeFilter(e) {
    const type = e.target.value
    setFilters((f) => ({
      ...f,
      type,
      category:
        !type || CATEGORIES_FOR_TYPE[type].includes(f.category) ? f.category : '',
    }))
  }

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

  const totals = transactions.reduce(
    (acc, t) => {
      if (t.type === 'INCOME') acc.income += Number(t.amount)
      else acc.expenses += Number(t.amount)
      return acc
    },
    { income: 0, expenses: 0 },
  )
  const filtered = Object.values(filters).some(Boolean)
  const netCashFlow = totals.income - totals.expenses

  // Group transactions by category (and type) for category view
  const categoryGroups = useMemo(() => groupByCategory(transactions), [transactions])

  return (
    <>
      {/* The first thing on the page is the way to add something. Someone who
          opens Transactions usually came to record one, not to read the list. */}
      <section className="panel" id="add-transaction-section">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">New Entry</p>
            <h2>Add transaction</h2>
          </div>
        </div>
        <TransactionForm
          goals={goals}
          submitLabel="Add transaction"
          onSubmit={createTransaction}
        />
      </section>

      {showImport && (
        <ImportPanel
          validUser={validUser}
          onImported={() => {
            loadTransactions()
          }}
        />
      )}

      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Ledger</p>
            <h2>Transactions</h2>
          </div>
          <div className="form-actions">
            {/* View Mode Toggle */}
            <div className="view-mode-toggle">
              <button
                type="button"
                className={`view-mode-pill ${viewMode === 'table' ? 'active' : ''}`}
                onClick={() => setViewMode('table')}
                title="Scannable Table view"
              >
                <IconList size={14} /> List
              </button>
              <button
                type="button"
                className={`view-mode-pill ${viewMode === 'category' ? 'active' : ''}`}
                onClick={() => setViewMode('category')}
                title="Grouped by Category"
              >
                <IconLayers size={14} /> By Category
              </button>
              <button
                type="button"
                className={`view-mode-pill ${viewMode === 'grid' ? 'active' : ''}`}
                onClick={() => setViewMode('grid')}
                title="Cards view"
              >
                <IconGrid size={14} /> Cards
              </button>
            </div>

            <button
              type="button"
              className={`ghost ${showImport ? 'active' : ''}`}
              onClick={() => setShowImport(!showImport)}
              title="Upload transactions file"
            >
              <IconUpload size={14} />
              {showImport ? 'Hide import' : 'Import'}
            </button>
            <button
              type="button"
              className="ghost"
              onClick={exportTransactions}
              disabled={!validUser || loading || exporting || transactions.length === 0}
              title="Download the transactions shown as a CSV file"
            >
              <IconDownload size={14} />
              {exporting ? 'Exporting…' : 'Export'}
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

        {/* Unified Filter Toolbar */}
        <form className="filter-toolbar" onSubmit={(e) => e.preventDefault()}>
          <label className="filter-group">
            <span>Search</span>
            <input
              type="search"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Note or category, e.g. uber"
              maxLength={100}
            />
          </label>

          <label className="filter-group">
            <span>Type</span>
            <select value={filters.type} onChange={setTypeFilter}>
              <option value="">All Types</option>
              <option value="INCOME">Income</option>
              <option value="EXPENSE">Expense</option>
            </select>
          </label>

          <label className="filter-group">
            <span>Category</span>
            <select value={filters.category} onChange={setFilter('category')}>
              <option value="">All Categories</option>
              {categoryOptions.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-group">
            <span>From</span>
            <input
              type="date"
              value={filters.start_date}
              onChange={setFilter('start_date')}
            />
          </label>

          <label className="filter-group">
            <span>To</span>
            <input
              type="date"
              value={filters.end_date}
              onChange={setFilter('end_date')}
              min={filters.start_date || undefined}
            />
          </label>

          {filtered && (
            <div style={{ alignSelf: 'flex-end', marginLeft: 'auto' }}>
              <button
                type="button"
                className="ghost small"
                onClick={clearFilters}
              >
                Clear filters
              </button>
            </div>
          )}
        </form>

        {/* High Glance-Value Metric Summary Strip */}
        <div className="summary">
          <Stat
            label="Transactions shown"
            value={transactions.length}
            // The totals add up only the rows loaded so far, so say when
            // there are more still to load.
            subtext={hasMore ? 'More below: use Load more' : 'Covering active filter'}
            tone="neutral"
          />
          <Stat
            label="Total income"
            value={`+${money(totals.income)}`}
            tone="positive"
            icon={<IconArrowUpRight size={16} />}
          />
          <Stat
            label="Total expenses"
            value={`−${money(totals.expenses)}`}
            tone="negative"
            icon={<IconArrowDownLeft size={16} />}
          />
          <Stat
            label="Net cash flow"
            value={`${netCashFlow >= 0 ? '+' : '−'}${money(Math.abs(netCashFlow))}`}
            tone={netCashFlow >= 0 ? 'positive' : 'negative'}
            subtext={netCashFlow >= 0 ? 'Surplus' : 'Deficit'}
          />
        </div>

        <AsyncState
          loading={loading}
          error={error}
          isEmpty={transactions.length === 0}
          what="transactions"
          emptyMessage={
            filtered
              ? 'No transactions match these filters.'
              : 'No transactions yet.'
          }
          emptyHint={
            filtered
              ? 'Clear the filters above to see everything.'
              : 'Use the form above, or import a CSV or Excel file.'
          }
          onRetry={loadTransactions}
        >
          {/* Render Selected View Mode */}
          {viewMode === 'table' && (
            <div className="ledger-table-wrap">
              <table className="ledger-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Category & Note</th>
                    <th>Type</th>
                    <th>Payment</th>
                    <th>Goal</th>
                    <th style={{ textAlign: 'right' }}>Amount</th>
                    <th style={{ textAlign: 'right' }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {transactions.map((t) => (
                    <TransactionRow
                      key={t.id}
                      transaction={t}
                      goals={goals}
                      onUpdate={updateTransaction}
                      onDelete={deleteTransaction}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {viewMode === 'category' && (
            <div className="category-groups-wrap">
              {categoryGroups.map((group) => (
                <CategoryGroupItem
                  key={`${group.type}-${group.name}`}
                  group={group}
                  totalExpenses={totals.expenses}
                  onDelete={deleteTransaction}
                />
              ))}
            </div>
          )}

          {viewMode === 'grid' && (
            <div className="goal-grid" style={{ marginTop: '16px' }}>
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
          )}

          {hasMore && (
            <div style={{ display: 'flex', justifyContent: 'center', marginTop: '16px' }}>
              <button
                type="button"
                className="ghost"
                onClick={loadMore}
                disabled={loadingMore}
              >
                {loadingMore ? 'Loading…' : 'Load more'}
              </button>
            </div>
          )}
        </AsyncState>
      </section>

    </>
  )
}
