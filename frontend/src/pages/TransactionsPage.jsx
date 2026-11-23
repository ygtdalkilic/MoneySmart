import { useEffect, useRef, useState } from 'react'
import { useOutletContext, useSearchParams } from 'react-router'
import { api } from '../api.js'
import {
  BUDGET_CATEGORIES,
  INCOME_CATEGORIES,
  OTHER_CATEGORY,
  SAVINGS_CATEGORY,
} from '../categories.js'
import AsyncState, { ErrorNote } from '../components/AsyncState.jsx'
import { IconDownload, IconPlus, IconUpload } from '../components/Icons.jsx'
import ImportPanel from '../components/ImportPanel.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Stat from '../components/Stat.jsx'
import TransactionRow from '../components/TransactionRow.jsx'
import { useData, useLoad } from '../data.js'
import { dateRanges, localDate, money } from '../format.js'
import { groupByDay } from '../transactionDays.js'

// Rows per page. The backend's default is also 50; it is sent anyway so the
// "was that the last page?" check below never depends on a hidden default.
const PAGE_SIZE = 50

// How long typing must pause before the search runs, so typing "uber" asks
// the backend once instead of four times.
const SEARCH_DELAY_MS = 300

const FILTER_NAMES = ['type', 'category', 'start_date', 'end_date', 'q']

const CATEGORIES_FOR_TYPE = {
  INCOME: [...INCOME_CATEGORIES, OTHER_CATEGORY],
  EXPENSE: [...BUDGET_CATEGORIES, SAVINGS_CATEGORY],
}
const EVERY_CATEGORY = [...BUDGET_CATEGORIES, SAVINGS_CATEGORY, ...INCOME_CATEGORIES]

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

function dayHeading(isoDay) {
  return localDate(isoDay).toLocaleDateString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

export default function TransactionsPage() {
  const { openAdd } = useOutletContext()
  const { changed } = useData()

  // The filters live in the address (?category=Dining&start_date=...), not
  // only in memory. That is what lets a budget card or a report row link
  // straight to "these transactions", and it means the back button and a
  // reload keep the filters.
  const [params, setParams] = useSearchParams()
  const filters = Object.fromEntries(FILTER_NAMES.map((name) => [name, params.get(name) ?? '']))
  const filtered = Object.values(filters).some(Boolean)

  function setFilters(changes) {
    const next = new URLSearchParams(params)
    for (const [name, value] of Object.entries(changes)) {
      if (value) next.set(name, value)
      else next.delete(name)
    }
    // replace: typing in the search box must not add a history entry per key.
    setParams(next, { replace: true })
  }

  const [showImport, setShowImport] = useState(params.get('import') === '1')
  const [searchText, setSearchText] = useState(filters.q)
  // Pages loaded with "Load more", kept together with the first page they
  // were added under. When a new first page arrives (new filters, or a row
  // changed), `under` no longer matches and they are ignored: the list starts
  // again from the top, because rows can move between pages.
  const [more, setMore] = useState({ under: null, pages: [], hasMore: false })
  const [loadingMore, setLoadingMore] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [actionError, setActionError] = useState(null)

  // The first page, the totals for the whole filter, and the goals (to name
  // the goal a transaction went toward). The totals come from the backend:
  // they cover every matching row, not only the rows loaded so far.
  const filterKey = FILTER_NAMES.map((name) => filters[name]).join('|')
  const { data, loading, error, reload } = useLoad(async () => {
    const [firstPage, totals, goals] = await Promise.all([
      api.listTransactions({ ...filters, limit: PAGE_SIZE }),
      api.summarizeTransactions(filters),
      api.listGoals(),
    ])
    return { firstPage, totals, goals }
  }, [filterKey])

  const firstPage = data?.firstPage ?? []
  const extraPages = more.under === firstPage ? more.pages : []
  // A full page means there may be more; a short one was the last.
  const hasMore =
    more.under === firstPage ? more.hasMore : firstPage.length === PAGE_SIZE

  const transactions = [...firstPage, ...extraPages.flat()]
  const totals = data?.totals
  const goals = data?.goals ?? []

  // Guards "Load more" against an answer that arrives after the filters have
  // changed: only the newest request's answer is used.
  const newestMore = useRef(0)

  async function loadMore() {
    const id = ++newestMore.current
    setActionError(null)
    setLoadingMore(true)
    try {
      const page = await api.listTransactions({
        ...filters,
        limit: PAGE_SIZE,
        offset: transactions.length,
      })
      if (id === newestMore.current) {
        setMore({
          under: firstPage,
          pages: [...extraPages, page],
          hasMore: page.length === PAGE_SIZE,
        })
      }
    } catch (err) {
      if (id === newestMore.current) setActionError(err.message)
    } finally {
      if (id === newestMore.current) setLoadingMore(false)
    }
  }

  // Runs the search once typing has paused. Every key press cancels the
  // previous timer, so only the last one counts.
  useEffect(() => {
    const timer = setTimeout(() => {
      const q = searchText.trim()
      if (q !== filters.q) setFilters({ q })
    }, SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only typing restarts the timer
  }, [searchText])

  function clearFilters() {
    setSearchText('')
    setParams({}, { replace: true })
  }

  // The category list offers what fits the chosen type, and changing the type
  // drops a category that no longer fits, so the list never silently filters
  // down to nothing.
  const categoryOptions = filters.type ? CATEGORIES_FOR_TYPE[filters.type] : EVERY_CATEGORY

  function changeType(e) {
    const type = e.target.value
    const fits = !type || CATEGORIES_FOR_TYPE[type].includes(filters.category)
    setFilters({ type, category: fits ? filters.category : '' })
  }

  const ranges = dateRanges()
  const activeRange =
    ranges.find((r) => r.start === filters.start_date && r.end === filters.end_date)?.key ?? ''

  // "From" and "To" only show for "Custom dates…". The ready-made ranges
  // cover what people usually want, and two date boxes that are always
  // there make the filters look busier than they are.
  const [pickingDates, setPickingDates] = useState(false)
  const customDates =
    pickingDates || (Boolean(filters.start_date || filters.end_date) && !activeRange)

  function changeRange(e) {
    if (e.target.value === 'custom') {
      setPickingDates(true)
      return
    }
    setPickingDates(false)
    const range = ranges.find((r) => r.key === e.target.value)
    setFilters({ start_date: range?.start ?? '', end_date: range?.end ?? '' })
  }

  // On a phone only the search box shows at first; the rest of the filters
  // open from a button, so the list is on the first screen.
  const [showFilters, setShowFilters] = useState(false)
  const otherFilterCount = ['type', 'category', 'start_date'].filter((name) => filters[name]).length

  // Every change goes through changed(), which reloads this page and tells
  // the rest of the app (the alerts bell, for one) that data moved.
  async function updateTransaction(id, changes) {
    await api.updateTransaction(id, changes)
    changed()
  }

  async function deleteTransaction(id) {
    await api.deleteTransaction(id)
    changed()
  }

  async function exportTransactions() {
    setActionError(null)
    setExporting(true)
    try {
      saveFile(await api.exportTransactions(filters))
    } catch (err) {
      setActionError(err.message)
    } finally {
      setExporting(false)
    }
  }

  const leftOver = Number(totals?.net ?? 0)

  return (
    <>
      <PageHeader
        title="Transactions"
        description="Everything you earned, spent and saved."
        action={
          <div className="form-actions page-actions">
            <button type="button" className="ghost" onClick={() => setShowImport(!showImport)}>
              <IconUpload size={14} />
              {showImport ? 'Hide import' : 'Import'}
            </button>
            <button
              type="button"
              className="ghost"
              onClick={exportTransactions}
              disabled={exporting || transactions.length === 0}
              title="Download every transaction that matches the filters as a CSV file"
            >
              <IconDownload size={14} />
              {exporting ? 'Exporting…' : 'Export'}
            </button>
            <button type="button" className="desktop-only" onClick={openAdd}>
              <IconPlus size={15} /> Add transaction
            </button>
          </div>
        }
      />

      {showImport && <ImportPanel onImported={changed} />}

      <section className="panel">
        <form className={`filter-toolbar${showFilters ? ' open' : ''}`} onSubmit={(e) => e.preventDefault()}>
          <label className="filter-group filter-search">
            <span>Search</span>
            <input
              type="search"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Note or category, e.g. uber"
              maxLength={100}
            />
          </label>

          <button
            type="button"
            className="ghost filter-toggle"
            aria-expanded={showFilters}
            onClick={() => setShowFilters(!showFilters)}
          >
            Filters{otherFilterCount > 0 ? ` (${otherFilterCount})` : ''}
          </button>

          <label className="filter-group filter-extra">
            <span>When</span>
            <select value={customDates ? 'custom' : activeRange} onChange={changeRange}>
              <option value="">Any time</option>
              {ranges.map((r) => (
                <option key={r.key} value={r.key}>
                  {r.label}
                </option>
              ))}
              <option value="custom">Custom dates…</option>
            </select>
          </label>

          <label className="filter-group filter-extra">
            <span>Type</span>
            <select value={filters.type} onChange={changeType}>
              <option value="">All</option>
              <option value="INCOME">Income</option>
              <option value="EXPENSE">Expense</option>
            </select>
          </label>

          <label className="filter-group filter-extra">
            <span>Category</span>
            <select
              value={filters.category}
              onChange={(e) => setFilters({ category: e.target.value })}
            >
              <option value="">All</option>
              {categoryOptions.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>
          </label>

          {customDates && (
            <>
              <label className="filter-group filter-extra">
                <span>From</span>
                <input
                  type="date"
                  value={filters.start_date}
                  onChange={(e) => setFilters({ start_date: e.target.value })}
                />
              </label>

              <label className="filter-group filter-extra">
                <span>To</span>
                <input
                  type="date"
                  value={filters.end_date}
                  onChange={(e) => setFilters({ end_date: e.target.value })}
                  min={filters.start_date || undefined}
                />
              </label>
            </>
          )}

          {filtered && (
            <button type="button" className="ghost small filter-clear" onClick={clearFilters}>
              Clear filters
            </button>
          )}
        </form>

        {totals && (
          <div className="summary">
            <Stat
              label={filtered ? 'Matching transactions' : 'Transactions'}
              value={totals.count.toLocaleString()}
              subtext={
                transactions.length < totals.count
                  ? `Showing the newest ${transactions.length}`
                  : 'All shown below'
              }
            />
            <Stat label="Income" value={money(totals.income)} tone="positive" />
            <Stat label="Spending" value={money(totals.spending)} tone="negative" />
            <Stat label="Saved" value={money(totals.saved)} />
            <Stat
              label="Left over"
              value={`${leftOver < 0 ? '−' : ''}${money(Math.abs(leftOver))}`}
              tone={leftOver >= 0 ? 'positive' : 'negative'}
            />
          </div>
        )}

        {actionError && <ErrorNote message={actionError} />}

        <AsyncState
          loading={loading && !data}
          error={error}
          isEmpty={transactions.length === 0}
          what="transactions"
          emptyMessage={filtered ? 'No transactions match these filters.' : 'No transactions yet.'}
          emptyHint={
            filtered
              ? 'Clear the filters above to see everything.'
              : 'Add your first one, or import a CSV or Excel file from your bank.'
          }
          emptyAction={
            filtered ? (
              <button type="button" className="ghost small" onClick={clearFilters}>
                Clear filters
              </button>
            ) : (
              <button type="button" className="small" onClick={openAdd}>
                <IconPlus size={13} /> Add transaction
              </button>
            )
          }
          onRetry={reload}
        >
          {groupByDay(transactions).map((day) => (
            <section key={day.date} className="tx-day">
              <h3 className="tx-day-heading">{dayHeading(day.date)}</h3>
              <ul className="tx-list">
                {day.transactions.map((t) => (
                  <TransactionRow
                    key={t.id}
                    transaction={t}
                    goals={goals}
                    onUpdate={updateTransaction}
                    onDelete={deleteTransaction}
                  />
                ))}
              </ul>
            </section>
          ))}

          {hasMore && (
            <div className="load-more">
              <button type="button" className="ghost" onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? 'Loading…' : 'Load more'}
              </button>
            </div>
          )}
        </AsyncState>
      </section>
    </>
  )
}
