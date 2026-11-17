import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { api } from '../api.js'
import AsyncState, { ErrorNote } from '../components/AsyncState.jsx'
import BudgetCard from '../components/BudgetCard.jsx'
import BudgetForm from '../components/BudgetForm.jsx'
import { IconChevronLeft, IconChevronRight, IconPlus } from '../components/Icons.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Stat from '../components/Stat.jsx'
import { byMostUsed } from '../dashboardMetrics.js'
import { useData, useLoad } from '../data.js'
import { currentMonthKey, money, monthKeyLabel, monthRange, shiftMonth } from '../format.js'

// One month at a time. The page used to list every month ever budgeted, one
// under another, so it only ever grew; now the arrows move between months
// and the page always answers one question: how is this month going?
export default function BudgetsPage() {
  const { changed } = useData()
  const [params] = useSearchParams()
  const thisMonth = currentMonthKey()
  const [month, setMonth] = useState(thisMonth)
  const lastMonth = shiftMonth(month, -1)
  const [showForm, setShowForm] = useState(params.get('add') === '1')

  // This month's budgets and totals, plus last month's budgets, which is
  // what "Copy from last month" would copy.
  const { data, loading, error, reload } = useLoad(async () => {
    const [budgets, summary, previous] = await Promise.all([
      api.listBudgets({ month }),
      api.getBudgetSummary(month),
      api.listBudgets({ month: lastMonth }),
    ])
    return { budgets, summary, previous }
  }, [month])

  const budgets = byMostUsed(data?.budgets ?? [])
  const summary = data?.summary

  // Categories budgeted last month that have no budget this month yet. The
  // button is offered while there is anything left to copy, not only on a
  // completely empty month.
  const have = new Set(budgets.map((b) => b.category))
  const toCopy = (data?.previous ?? []).filter((b) => !have.has(b.category))

  const [copying, setCopying] = useState(false)
  const [copyError, setCopyError] = useState(null)

  async function copyLastMonth() {
    setCopying(true)
    setCopyError(null)
    try {
      await api.copyBudgets({ from_month: lastMonth, to_month: month })
      changed()
    } catch (err) {
      setCopyError(err.message)
    } finally {
      setCopying(false)
    }
  }

  async function createBudget(values) {
    await api.createBudget(values)
    changed()
  }

  async function updateBudget(id, changes) {
    await api.updateBudget(id, changes)
    changed()
  }

  async function deleteBudget(id) {
    await api.deleteBudget(id)
    changed()
  }

  const remaining = Number(summary?.remaining ?? 0)
  const unbudgeted = Number(summary?.unbudgeted_spent ?? 0)
  const { start, end } = monthRange(month)

  return (
    <>
      <PageHeader
        title="Budgets"
        description="A monthly limit for each category, and how much of it is left."
        action={
          <button
            type="button"
            className={showForm ? 'ghost' : ''}
            onClick={() => setShowForm(!showForm)}
          >
            {showForm ? 'Close' : <><IconPlus size={15} /> Add budget</>}
          </button>
        }
      />

      {showForm && (
        <section className="panel">
          <div className="panel-head">
            <h2>Add budget</h2>
          </div>
          {/* key: a new form when the month changes, so it starts on the
              month being looked at. */}
          <BudgetForm
            key={month}
            startMonth={month}
            submitLabel="Add budget"
            onSubmit={createBudget}
          />
        </section>
      )}

      <section className="panel">
        <div className="month-nav">
          <button
            type="button"
            className="ghost icon-button"
            onClick={() => setMonth(lastMonth)}
            aria-label="Previous month"
          >
            <IconChevronLeft size={18} />
          </button>
          <h2 aria-live="polite">{monthKeyLabel(month)}</h2>
          <button
            type="button"
            className="ghost icon-button"
            onClick={() => setMonth(shiftMonth(month, 1))}
            aria-label="Next month"
          >
            <IconChevronRight size={18} />
          </button>
          {month !== thisMonth && (
            <button type="button" className="ghost small" onClick={() => setMonth(thisMonth)}>
              Back to this month
            </button>
          )}
        </div>

        {summary && (
          <div className="summary">
            <Stat label="Budgeted" value={money(summary.limit)} />
            <Stat label="Spent" value={money(summary.spent)} />
            <Stat
              label={remaining < 0 ? 'Over' : 'Left'}
              value={money(Math.abs(remaining))}
              tone={remaining < 0 ? 'alert' : 'positive'}
              subtext={
                summary.over_count + summary.near_count === 0
                  ? 'Every budget is on track'
                  : `${summary.over_count} over, ${summary.near_count} near the limit`
              }
            />
            <Stat
              label="Spent outside budgets"
              value={money(unbudgeted)}
              subtext="In categories with no budget"
            />
          </div>
        )}

        {unbudgeted > 0 && (
          <p className="muted small">
            A budget only counts expenses in its own category.{' '}
            <Link to={`/reports?start_date=${start}&end_date=${end}`}>
              See all of {monthKeyLabel(month)} by category
            </Link>{' '}
            to find what is not budgeted yet.
          </p>
        )}

        {toCopy.length > 0 && (
          <div className="copy-offer">
            <p>
              {budgets.length === 0
                ? `${monthKeyLabel(month)} has no budgets yet.`
                : `${toCopy.length} of last month's budgets ${toCopy.length === 1 ? 'is' : 'are'} not set for ${monthKeyLabel(month)}.`}{' '}
              Copy {toCopy.map((b) => b.category).join(', ')} from {monthKeyLabel(lastMonth)}?
            </p>
            <button type="button" className="ghost" onClick={copyLastMonth} disabled={copying}>
              {copying ? 'Copying…' : 'Copy from last month'}
            </button>
          </div>
        )}
        {copyError && <ErrorNote message={copyError} />}

        <AsyncState
          loading={loading && !data}
          error={error}
          isEmpty={budgets.length === 0}
          what="budgets"
          emptyMessage={`No budgets for ${monthKeyLabel(month)}.`}
          emptyHint="Set a limit on a category, such as Dining, to see how much of it is left."
          emptyAction={
            !showForm && (
              <button type="button" className="small" onClick={() => setShowForm(true)}>
                <IconPlus size={13} /> Add budget
              </button>
            )
          }
          onRetry={reload}
        >
          <div className="goal-grid">
            {budgets.map((b) => (
              <BudgetCard key={b.id} budget={b} onUpdate={updateBudget} onDelete={deleteBudget} />
            ))}
          </div>
        </AsyncState>
      </section>
    </>
  )
}
