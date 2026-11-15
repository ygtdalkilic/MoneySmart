import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { currentMonthKey, money, monthKeyLabel, previousMonthKey } from '../format.js'
import AsyncState, { ErrorNote } from './AsyncState.jsx'
import BudgetCard from './BudgetCard.jsx'
import BudgetForm from './BudgetForm.jsx'
import BudgetWarnings from './BudgetWarnings.jsx'
import Stat from './Stat.jsx'

// A budget covers a calendar month, so budgets group by month. The API
// returns them newest month first and names the month itself, so nothing
// here has to work one out from a pair of dates.
function groupByMonth(budgets, thisMonth) {
  const groups = new Map()
  for (const b of budgets) {
    if (!groups.has(b.month)) {
      groups.set(b.month, {
        key: b.month,
        label: b.month_label,
        current: b.month === thisMonth,
        budgets: [],
      })
    }
    groups.get(b.month).budgets.push(b)
  }
  return [...groups.values()]
}

export default function BudgetsSection({ validUser }) {
  const [budgets, setBudgets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Bumped when a budget is added, edited or deleted, which is when a
  // warning can appear or disappear. The warnings panel reloads with it.
  // It is deliberately not bumped by the first load: the panel already
  // fetches when it mounts, and bumping here would make that a second,
  // identical request on every visit to the page.
  const [budgetsVersion, setBudgetsVersion] = useState(0)

  const budgetsChanged = () => setBudgetsVersion((version) => version + 1)

  // The Refresh button means "show me the current state", so it reloads the
  // warnings panel too, not just the list below it.
  async function refreshAll() {
    await loadBudgets()
    budgetsChanged()
  }

  const latestRequest = useRef(0)

  const loadBudgets = useCallback(async () => {
    const requestId = ++latestRequest.current
    const isLatest = () => requestId === latestRequest.current

    setError(null)
    if (!validUser) {
      setBudgets([])
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const data = await api.listBudgets()
      if (isLatest()) setBudgets(data)
    } catch (err) {
      if (isLatest()) {
        setBudgets([])
        setError(err.message)
      }
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [validUser])

  useEffect(() => {
    loadBudgets()
  }, [loadBudgets])

  async function createBudget(values) {
    await api.createBudget(values)
    await loadBudgets()
    budgetsChanged()
  }

  async function updateBudget(id, changes) {
    await api.updateBudget(id, changes)
    await loadBudgets()
    budgetsChanged()
  }

  async function deleteBudget(id) {
    await api.deleteBudget(id)
    await loadBudgets()
    budgetsChanged()
  }

  const thisMonth = currentMonthKey()
  const lastMonth = previousMonthKey()

  // MS-105: copy last month's budgets into this month.
  const [copying, setCopying] = useState(false)
  const [copyResult, setCopyResult] = useState(null)
  const [copyError, setCopyError] = useState(null)

  async function copyLastMonth() {
    setCopying(true)
    setCopyError(null)
    setCopyResult(null)
    try {
      const result = await api.copyBudgets({ from_month: lastMonth, to_month: thisMonth })
      const count = result.created.length
      setCopyResult(
        count === 0
          ? `Nothing to copy: ${monthKeyLabel(thisMonth)} already has these budgets.`
          : `Copied ${count} budget${count === 1 ? '' : 's'} from ${monthKeyLabel(lastMonth)}.`,
      )
      await loadBudgets()
      budgetsChanged()
    } catch (err) {
      setCopyError(err.message)
    } finally {
      setCopying(false)
    }
  }

  const current = budgets.filter((b) => b.month === thisMonth)
  // Offered only on an empty month that has something to copy, so the button
  // goes away as soon as it has done its job.
  const canCopy =
    validUser &&
    !loading &&
    !error &&
    current.length === 0 &&
    budgets.some((b) => b.month === lastMonth)
  const totals = current.reduce(
    (acc, b) => {
      acc.limit += Number(b.amount)
      acc.spent += Number(b.spent_amount)
      if (b.alert_status !== 'OK') acc.alerts += 1
      return acc
    },
    { limit: 0, spent: 0, alerts: 0 },
  )

  return (
    <>
      {/* The first thing on the page is the way to add something. Someone who
          opens Budgets usually came to set one, not to read the list. */}
      <section className="panel" id="add-budget-section">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">New Category Limit</p>
            <h2>Add budget</h2>
          </div>
          {canCopy && (
            <div className="form-actions">
              <button type="button" onClick={copyLastMonth} disabled={copying}>
                {copying ? 'Copying…' : 'Copy from last month'}
              </button>
            </div>
          )}
        </div>
        {canCopy && (
          <p className="muted small">
            {monthKeyLabel(thisMonth)} has no budgets yet. Copy
            {' '}{monthKeyLabel(lastMonth)}&apos;s categories and limits, then
            adjust any that should change.
          </p>
        )}
        {copyResult && <p className="muted small" role="status">{copyResult}</p>}
        {copyError && <ErrorNote message={copyError} />}
        <BudgetForm submitLabel="Add budget" onSubmit={createBudget} />
      </section>

      <BudgetWarnings refreshKey={budgetsVersion} />

      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Spending Guardrails</p>
            <h2>Budgets</h2>
          </div>
          <div className="form-actions">
            <button
              type="button"
              className="ghost"
              onClick={refreshAll}
              disabled={!validUser || loading}
            >
              {loading ? 'Loading…' : 'Refresh'}
            </button>
          </div>
        </div>

        <div className="summary">
          <Stat
            label="Budgeted limit"
            value={money(totals.limit)}
            tone="neutral"
            subtext="This month"
          />
          <Stat
            label="Spent so far"
            value={money(totals.spent)}
            tone={totals.spent > totals.limit && totals.limit > 0 ? 'negative' : 'neutral'}
          />
          <Stat
            label="Remaining buffer"
            value={money(totals.limit - totals.spent)}
            tone={totals.limit - totals.spent >= 0 ? 'positive' : 'alert'}
            subtext={totals.limit - totals.spent >= 0 ? 'Within budget' : 'Over budget'}
          />
          <Stat
            label="Active alerts"
            value={totals.alerts}
            tone={totals.alerts > 0 ? 'alert' : 'positive'}
            subtext={totals.alerts > 0 ? `${totals.alerts} warning/exceeded` : 'All guardrails safe'}
          />
        </div>
        <p className="muted small">
          Totals cover this month's budgets. A budget counts every expense in
          the same category dated inside its month.
        </p>

        <AsyncState
          loading={loading}
          error={error}
          isEmpty={budgets.length === 0}
          what="budgets"
          emptyMessage="No budgets yet."
          emptyHint="Use the form above to start tracking a category."
          onRetry={loadBudgets}
        >
          {groupByMonth(budgets, thisMonth).map((group) => (
            <div key={group.key} className="period-group">
              <h3 className="period-heading">
                {group.label}
                {group.current && <span className="badge badge-ok">Current</span>}
              </h3>
              <div className="goal-grid">
                {group.budgets.map((b) => (
                  <BudgetCard
                    key={b.id}
                    budget={b}
                    onUpdate={updateBudget}
                    onDelete={deleteBudget}
                  />
                ))}
              </div>
            </div>
          ))}
        </AsyncState>
      </section>

    </>
  )
}
