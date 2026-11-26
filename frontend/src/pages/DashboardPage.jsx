import { useEffect, useState } from 'react'
import { Link, useNavigate, useOutletContext } from 'react-router'
import { api } from '../api.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import { billStatusClass, dueText } from '../billStatus.js'
import { alertClass, alertLabel } from '../budgetAlerts.js'
import { categoryColor } from '../categories.js'
import { Empty, ErrorNote, Loading } from '../components/AsyncState.jsx'
import { CategoryBreakdown, TrendChart } from '../components/LazyCharts.jsx'
import GetStarted from '../components/GetStarted.jsx'
import { IconPlus } from '../components/Icons.jsx'
import {
  billsToShow,
  byMostUsed,
  dueThisMonth,
  insights,
  ringBackground,
  ringSlices,
  savingsRate,
  suggestions,
} from '../dashboardMetrics.js'
import { useLoad } from '../data.js'
import {
  currentMonthKey,
  dateRanges,
  formatDate,
  money,
  monthRange,
  percentOf,
  shiftMonth,
  shortMonth,
  todayIso,
} from '../format.js'

// The periods the money card can show. Budgets, bills and goals below it are
// always about now, so the buttons sit inside the card they change.
const PERIOD_KEYS = ['this-month', 'last-month', 'last-3-months', 'this-year']

const TREND_MONTHS = 6

// One row per month for the trend chart, oldest first. A month with no
// transactions is not in the report, so it is filled in with zeros: a gap in
// the bars would look like missing data rather than a quiet month.
function trendRows(trend, thisMonth) {
  const byMonth = Object.fromEntries(
    trend.map((row) => [String(row.period_start).slice(0, 7), row]),
  )
  const rows = []
  for (let back = TREND_MONTHS - 1; back >= 0; back -= 1) {
    const key = shiftMonth(thisMonth, -back)
    const row = byMonth[key]
    rows.push({
      label: shortMonth(key),
      income: Number(row?.income ?? 0),
      spending: Number(row?.spending ?? 0),
      saved: Number(row?.saved ?? 0),
    })
  }
  return rows
}

function transactionsLink(filters) {
  return `/transactions?${new URLSearchParams(filters)}`
}

export default function DashboardPage() {
  const { user } = useAuth()
  const { openAdd } = useOutletContext()
  const navigate = useNavigate()

  const today = todayIso()
  const thisMonth = currentMonthKey()
  const periods = dateRanges().filter((range) => PERIOD_KEYS.includes(range.key))
  const [periodKey, setPeriodKey] = useState('this-month')
  const period = periods.find((range) => range.key === periodKey)

  useEffect(() => {
    document.title = 'Dashboard · MoneySmart'
  }, [])

  // The money card and the category chart: totals for the chosen period,
  // added up by the database.
  const report = useLoad(
    () =>
      api.getReport({ start_date: period.start, end_date: period.end, group_by: 'month' }),
    [period.start, period.end],
  )

  // Everything about "now". Loaded together so the page appears in one go.
  // The summary sentence and the estimate are extras: if either fails, the
  // rest of the dashboard still shows.
  const now = useLoad(async () => {
    const [trend, budgetSummary, budgets, bills, goals, recent, summary, estimate] =
      await Promise.all([
        api.getReport({
          start_date: monthRange(shiftMonth(thisMonth, -(TREND_MONTHS - 1))).start,
          end_date: monthRange(thisMonth).end,
          group_by: 'month',
        }),
        api.getBudgetSummary(thisMonth),
        api.listBudgets({ month: thisMonth }),
        api.listBills(today),
        api.listGoals(),
        api.listTransactions({ limit: 5 }),
        api.getSpendingSummary(today).catch(() => null),
        api.getSpendingEstimate(today).catch(() => null),
      ])
    return { trend, budgetSummary, budgets, bills, goals, recent, summary, estimate }
  }, [today, thisMonth])

  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
  const todayFormatted = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  })

  const header = (
    <header className="page-header dash-header">
      <div>
        <p className="mono-tag">{todayFormatted}</p>
        <h1>
          {greeting}, {nameOf(user)}
          <span className="dot-accent">.</span>
        </h1>
      </div>
    </header>
  )

  if (!now.data || !report.data) {
    const error = now.error ?? report.error
    return (
      <>
        {header}
        <section className="panel">
          {error ? (
            <ErrorNote
              message={error}
              onRetry={() => {
                now.reload()
                report.reload()
              }}
            />
          ) : (
            <Loading what="your dashboard" />
          )}
        </section>
      </>
    )
  }

  const { trend, budgetSummary, budgets, bills, goals, recent, summary, estimate } = now.data
  const totals = report.data.totals
  const income = Number(totals.income)
  const spending = Number(totals.spending)
  const saved = Number(totals.saved)
  const leftOver = Number(totals.net)

  const spendingByCategory = report.data.categories
    .filter((row) => Number(row.spending) > 0)
    .map((row) => ({ category: row.category, amount: Number(row.spending) }))

  const sortedBudgets = byMostUsed(budgets)
  const slices = ringSlices(sortedBudgets)
  const budgetLimit = Number(budgetSummary.limit)
  const budgetLeft = Number(budgetSummary.remaining)
  const unbudgeted = Number(budgetSummary.unbudgeted_spent)
  const hasBudgets = budgetSummary.budget_count > 0

  const attentionBills = billsToShow(bills)
  const stillToPay = dueThisMonth(bills, monthRange(thisMonth).end)
  const activeGoals = goals
    .filter((goal) => goal.status === 'ACTIVE')
    .sort((a, b) => a.target_date.localeCompare(b.target_date))

  const facts = insights({
    totals,
    categories: report.data.categories,
    budgets: periodKey === 'this-month' ? budgets : [],
    estimate,
  })
  // Ideas are always about this month and the goals ahead, whatever period
  // the money card shows.
  const ideas = suggestions({ today, budgets, goals, estimate })

  const isNewAccount = recent.length === 0

  const getStarted = (
    <GetStarted
      hasTransactions={recent.length > 0}
      hasBudget={budgets.length > 0}
      hasBillOrGoal={bills.length > 0 || goals.length > 0}
      onAdd={openAdd}
    />
  )

  // A brand-new account has nothing to show yet. Instead of a card of $0.00
  // and four empty boxes repeating the same three actions, it gets the
  // "Get started" steps alone. The rest appears as soon as anything is added.
  const nothingYet =
    isNewAccount && budgets.length === 0 && bills.length === 0 && goals.length === 0

  if (nothingYet) {
    return (
      <>
        {header}
        <GetStarted
          hasTransactions={false}
          hasBudget={false}
          hasBillOrGoal={false}
          onAdd={openAdd}
          alwaysShow
        />
      </>
    )
  }

  return (
    <>
      {header}

      {(now.error || report.error) && (
        <ErrorNote
          message={now.error ?? report.error}
          onRetry={() => {
            now.reload()
            report.reload()
          }}
        />
      )}

      {getStarted}

      {/* Top row: the money, and the budgets */}
      <section className="hero-bento-grid">
        <div className="bento-ink-card">
          <div className="period-pill-group" role="group" aria-label="Period">
            {periods.map((range) => (
              <button
                key={range.key}
                type="button"
                className={`period-pill ${periodKey === range.key ? 'active' : ''}`}
                aria-pressed={periodKey === range.key}
                onClick={() => setPeriodKey(range.key)}
              >
                {range.label}
              </button>
            ))}
          </div>

          <div>
            <p className="mono-tag" style={{ color: 'var(--ink-muted)' }}>
              Left over
            </p>
            <p className={`bento-amount-large${leftOver < 0 ? ' negative' : ''}`}>
              {leftOver < 0 ? '−' : ''}
              {money(Math.abs(leftOver))}
            </p>
            <p className="bento-caption">Income, minus spending, minus what you saved.</p>
          </div>

          <div className="bento-ink-metrics">
            <Metric label="Income" value={money(income)} />
            <Metric label="Spending" value={money(spending)} />
            <Metric label="Saved" value={money(saved)} tone="lime" />
            <Metric label="Savings rate" value={`${savingsRate(income, saved)}%`} tone="lime" />
          </div>

          {periodKey === 'this-month' && summary?.summary && (
            <p className="bento-caption">{summary.summary}</p>
          )}
        </div>

        <div className="bento-lime-card">
          {hasBudgets ? (
            <>
              <div className="bento-lime-top">
                <div>
                  <p className="mono-tag" style={{ color: '#59620c' }}>
                    {budgetLeft < 0 ? 'Over your budgets' : 'Left in your budgets'}
                  </p>
                  <p className="bento-lime-amount">{money(Math.abs(budgetLeft))}</p>
                  <p className="bento-lime-note">
                    {money(budgetSummary.spent)} of {money(budgetLimit)} used this month
                  </p>
                </div>
                <div
                  className="budget-ring"
                  style={{ background: ringBackground(slices) }}
                  role="img"
                  aria-label={`${percentOf(budgetSummary.spent, budgetLimit)}% of this month's budgets used`}
                >
                  <div className="budget-ring-inner">
                    <strong>{percentOf(budgetSummary.spent, budgetLimit)}%</strong>
                    <span>used</span>
                  </div>
                </div>
              </div>
              <div className="bento-lime-bottom">
                <div className="budget-ring-legend">
                  {sortedBudgets.slice(0, 5).map((budget) => (
                    <div key={budget.id} className="budget-ring-legend-item">
                      <span
                        className="budget-ring-dot"
                        style={{ background: categoryColor(budget.category) }}
                      />
                      <span>{budget.category}</span>
                    </div>
                  ))}
                </div>
                {/* Spending in categories that have no budget. Without this
                    line the card silently ignored rent with no budget. */}
                <div className="budget-limit-line">
                  <span>Spent outside budgets</span>
                  <span>{money(unbudgeted)}</span>
                </div>
              </div>
            </>
          ) : (
            <div className="bento-lime-empty">
              <p className="mono-tag" style={{ color: '#59620c' }}>
                Budgets
              </p>
              <p className="bento-lime-note">
                No budgets for this month yet. A budget puts a limit on a
                category and shows how much of it is left.
              </p>
              <Link to="/budgets?add=1" className="button">
                <IconPlus size={15} /> Set a budget
              </Link>
            </div>
          )}
        </div>
      </section>

      {(facts.length > 0 || ideas.length > 0) && (
        <section className="panel">
          <div className="panel-head">
            <h2>Worth knowing</h2>
          </div>
          {facts.length > 0 && (
            <ul className="tips-list">
              {facts.map((fact) => (
                <li key={fact}>{fact}</li>
              ))}
            </ul>
          )}
          {ideas.length > 0 && (
            <>
              <h3 className="mono-tag tips-subhead">Ideas from your numbers</h3>
              <ul className="tips-list">
                {ideas.map((idea) => (
                  <li key={idea}>{idea}</li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}

      <section className="dash-grid">
        {/* Bills */}
        <div className="panel">
          <WidgetHead title="Bills" to="/bills" link="All bills" />
          {attentionBills.length === 0 ? (
            <Empty
              message="No bills yet."
              hint="Add rent or a subscription to be reminded before it is due."
              action={
                <Link to="/bills?add=1" className="button ghost small">
                  <IconPlus size={13} /> Add a bill
                </Link>
              }
            />
          ) : (
            <>
              <div className="activity-feed">
                {attentionBills.map((bill) => (
                  <Link key={bill.id} to="/bills" className="activity-row row-link">
                    <div className="activity-content">
                      <p className="activity-title">{bill.name}</p>
                      <p className="activity-meta">
                        {dueText(bill.days_until_due)} · {formatDate(bill.next_due_on)}
                      </p>
                    </div>
                    <span className={`badge ${billStatusClass(bill.status)}`}>
                      {money(bill.amount)}
                    </span>
                  </Link>
                ))}
              </div>
              <p className="widget-foot">
                Still to pay this month <strong>{money(stillToPay)}</strong>
              </p>
            </>
          )}
        </div>

        {/* Budgets, fullest first */}
        <div className="panel">
          <WidgetHead title="Budgets this month" to="/budgets" link="All budgets" />
          {sortedBudgets.length === 0 ? (
            <Empty
              message="No budgets for this month."
              hint="Set a limit on a category to see how much is left."
              action={
                <Link to="/budgets?add=1" className="button ghost small">
                  <IconPlus size={13} /> Set a budget
                </Link>
              }
            />
          ) : (
            <div className="widget-list">
              {sortedBudgets.slice(0, 4).map((b) => (
                <ProgressRow
                  key={b.id}
                  name={b.category}
                  badge={
                    <span className={`badge ${alertClass(b.alert_status)}`}>
                      {alertLabel(b.alert_status)}
                    </span>
                  }
                  percent={Number(b.spent_percent)}
                  color={
                    b.alert_status === 'EXCEEDED'
                      ? 'var(--danger)'
                      : b.alert_status === 'WARNING'
                        ? 'var(--warn)'
                        : categoryColor(b.category)
                  }
                  left={`${money(b.spent_amount)} of ${money(b.amount)}`}
                  right={
                    Number(b.remaining_amount) < 0
                      ? `${money(Math.abs(Number(b.remaining_amount)))} over`
                      : `${money(b.remaining_amount)} left`
                  }
                />
              ))}
            </div>
          )}
        </div>
      </section>

      {!isNewAccount && (
        <section className="dash-grid">
          <div className="panel">
            <div className="panel-head">
              <h2>Last {TREND_MONTHS} months</h2>
            </div>
            <TrendChart rows={trendRows(trend.trend, thisMonth)} />
          </div>

          <div className="panel">
            <div className="panel-head">
              <h2>Where it went</h2>
              <span className="mono-tag">{period.label}</span>
            </div>
            {spendingByCategory.length === 0 ? (
              <Empty
                message="No spending in this period."
                hint="Expenses you record appear here by category."
              />
            ) : (
              <CategoryBreakdown
                rows={spendingByCategory}
                onSelect={(category) =>
                  navigate(
                    transactionsLink({
                      category,
                      start_date: period.start,
                      end_date: period.end,
                    }),
                  )
                }
              />
            )}
          </div>
        </section>
      )}

      <section className="dash-grid">
        {/* Goals */}
        <div className="panel">
          <WidgetHead title="Saving goals" to="/goals" link="All goals" />
          {activeGoals.length === 0 ? (
            <Empty
              message="No active saving goals."
              hint="Set one to track what you are saving toward."
              action={
                <Link to="/goals?add=1" className="button ghost small">
                  <IconPlus size={13} /> Set a goal
                </Link>
              }
            />
          ) : (
            <div className="widget-list">
              {activeGoals.slice(0, 4).map((goal) => (
                <ProgressRow
                  key={goal.id}
                  name={goal.name}
                  badge={
                    <span className="mono-tag" style={{ color: 'var(--text-h)' }}>
                      {Math.round(Number(goal.progress_percent))}%
                    </span>
                  }
                  percent={Number(goal.progress_percent)}
                  color="var(--lime-bar)"
                  left={`${money(goal.saved_amount)} of ${money(goal.target_amount)}`}
                  right={`by ${formatDate(goal.target_date)}`}
                />
              ))}
            </div>
          )}
        </div>

        {/* Recent transactions */}
        <div className="panel">
          <WidgetHead title="Recent transactions" to="/transactions" link="All transactions" />
          {recent.length === 0 ? (
            <Empty
              message="No transactions yet."
              hint="Add one, or import a CSV or Excel file."
              action={
                <button type="button" className="ghost small" onClick={openAdd}>
                  <IconPlus size={13} /> Add transaction
                </button>
              }
            />
          ) : (
            <div className="activity-feed">
              {recent.map((t) => (
                <div key={t.id} className="activity-row">
                  <span className="category-dot" style={{ background: categoryColor(t.category) }} />
                  <div className="activity-content">
                    <p className="activity-title">{t.note || t.category}</p>
                    <p className="activity-meta">
                      {formatDate(t.occurred_on)}
                      {t.note ? ` · ${t.category}` : ''}
                    </p>
                  </div>
                  <p className={`activity-amount ${t.type === 'INCOME' ? 'positive' : 'negative'}`}>
                    {t.type === 'INCOME' ? '+' : '−'}
                    {money(t.amount)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {estimate?.available && estimate.categories.length > 0 && (
        <section className="panel">
          <div className="panel-head">
            <div className="panel-title-group">
              <h2>Next month, roughly</h2>
              <p className="muted small">
                The average of your last {estimate.months.length} full month
                {estimate.months.length === 1 ? '' : 's'}, by category. An
                estimate from your own history, not a forecast.
              </p>
            </div>
          </div>
          <div className="estimate-grid">
            {estimate.categories.slice(0, 8).map((c) => (
              <div key={c.category} className="estimate-item" title={c.reason}>
                <span className="category-dot" style={{ background: categoryColor(c.category) }} />
                <span>{c.category}</span>
                <strong>{money(c.estimate)}</strong>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  )
}

function Metric({ label, value, tone }) {
  return (
    <div>
      <div className="bento-metric-label">
        <span>{label}</span>
      </div>
      <p className="bento-metric-value" style={tone === 'lime' ? { color: 'var(--lime)' } : undefined}>
        {value}
      </p>
    </div>
  )
}

function WidgetHead({ title, to, link }) {
  return (
    <div className="panel-head">
      <h2>{title}</h2>
      <Link to={to} className="widget-header-link">
        {link}
      </Link>
    </div>
  )
}

// A name, a bar and two captions: used for budgets and for goals.
function ProgressRow({ name, badge, percent, color, left, right }) {
  return (
    <div className="kanso-goal-item">
      <div className="kanso-goal-header">
        <span>{name}</span>
        {badge}
      </div>
      <div className="kanso-goal-track">
        <div
          className="kanso-goal-fill"
          style={{ width: `${Math.min(100, Math.max(0, percent))}%`, background: color }}
        />
      </div>
      <div className="kanso-goal-footer">
        <span>{left}</span>
        <span>{right}</span>
      </div>
    </div>
  )
}
