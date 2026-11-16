import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api.js'
import { alertClass, alertLabel } from '../budgetAlerts.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import { Empty, ErrorNote, Loading } from '../components/AsyncState.jsx'
import DashboardCharts from '../components/DashboardCharts.jsx'
import {
  IconArrowDownLeft,
  IconArrowUpRight,
  IconPlus,
} from '../components/Icons.jsx'
import SpendingEstimateCard from '../components/SpendingEstimateCard.jsx'
import SpendingSummaryCard from '../components/SpendingSummaryCard.jsx'
import { formatDate, isCurrentPeriod, money, todayIso } from '../format.js'
import { calculateDashboardMetrics } from '../dashboardMetrics.js'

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

function getBudgetColor(index) {
  const colors = [
    'var(--coral)',
    'var(--sky)',
    'var(--lime-bar)',
    'var(--warn)',
    'var(--ok)',
  ]

  return colors[index % colors.length]
}


function buildBudgetRing(budgets, totalLimit) {
  if (totalLimit <= 0 || budgets.length === 0) {
    return 'conic-gradient(var(--track) 0deg 360deg)'
  }

  let currentDegree = 0
  const segments = []

  budgets.forEach((budget, index) => {
    const spent = Math.min(
      Number(budget.spent_amount ?? 0),
      Number(budget.amount ?? 0),
    )

    const portion = spent / totalLimit
    const degrees = portion * 360
    const nextDegree = currentDegree + degrees

    segments.push(
      `${getBudgetColor(index)} ${currentDegree}deg ${nextDegree}deg`,
    )

    currentDegree = nextDegree
  })

  if (currentDegree < 360) {
    segments.push(`var(--track) ${currentDegree}deg 360deg`)
  }

  return `conic-gradient(${segments.join(', ')})`
}


function buildGeneralTips({
  income,
  spending,
  savingsRate,
  currentBudgets,
  activeGoals,
}) {

  const tips = []

  const hasExceededBudget = currentBudgets.some(
    (budget) => budget.alert_status === 'EXCEEDED',
  )

  const hasWarningBudget = currentBudgets.some(
    (budget) => budget.alert_status === 'WARNING',
  )

  if (hasExceededBudget) {
    tips.push(
      'One or more budgets are over their limit. Review those categories before adding more spending.',
    )
  } else if (hasWarningBudget) {
    tips.push(
      'One or more budgets are close to their limit. Check those categories before the end of the month.',
    )
  }

  if (income > 0 && spending > income) {
    tips.push(
      'Spending is currently higher than income for this period. Review your largest expense categories.',
    )
  } else if (income > 0 && savingsRate < 10) {
    tips.push(
      'Your current savings rate is below 10%. Small regular contributions can help build consistency.',
    )
  }

  if (activeGoals.length > 0) {
    tips.push(
      'Regular contributions can help keep active saving goals moving toward their target dates.',
    )
  }

  if (tips.length === 0) {
    tips.push(
      'Review your transactions regularly to keep categories, budgets and goals accurate.',
    )
  }

  return tips.slice(0, 3)
}

export default function DashboardPage() {
  const { user } = useAuth()

  const [transactions, setTransactions] = useState([])
  const [budgets, setBudgets] = useState([])
  const [goals, setGoals] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [spendingSummary, setSpendingSummary] = useState(null)
  const [summaryLoading, setSummaryLoading] = useState(true)
  const [summaryError, setSummaryError] = useState(null)
  const [estimate, setEstimate] = useState(null)
  const [estimateLoading, setEstimateLoading] = useState(true)
  const [estimateError, setEstimateError] = useState(null)

  // Period filter: 'This month' | 'Last month' | 'Year to date' | 'All time'
  const [period, setPeriod] = useState('This month')

  const loadDashboard = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const [txns, userBudgets, userGoals] = await Promise.all([
        // Every transaction, not just the first page: the totals and charts
        // add them all up.
        api.listAllTransactions(),
        api.listBudgets(),
        api.listGoals(),
      ])

      setTransactions(txns)
      setBudgets(userBudgets)
      setGoals(userGoals)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- load once on open
    loadDashboard()
  }, [loadDashboard])

  useEffect(() => {
    async function loadSpendingSummary() {
      try {
        setSummaryLoading(true)
        setSummaryError(null)

        const result = await api.getSpendingSummary()
        setSpendingSummary(result.summary)
      } catch (err) {
        setSummaryError(err.message)
      } finally {
        setSummaryLoading(false)
      }
    }

    loadSpendingSummary()
  }, [])

  useEffect(() => {
    async function loadEstimate() {
      try {
        setEstimateLoading(true)
        setEstimateError(null)

        setEstimate(await api.getSpendingEstimate())
      } catch (err) {
        setEstimateError(err.message)
      } finally {
        setEstimateLoading(false)
      }
    }

    loadEstimate()
  }, [])

  // Calculate filtered transactions according to selected period
  const today = todayIso()
  const currentYearMonth = today.slice(0, 7)
  const currentYear = today.slice(0, 4)

  const d = new Date()
  d.setMonth(d.getMonth() - 1)
  const pad = (n) => String(n).padStart(2, '0')
  const lastYearMonth = `${d.getFullYear()}-${pad(d.getMonth() + 1)}`

  const filteredTransactions = transactions.filter((t) => {
    if (period === 'This month') return t.occurred_on.startsWith(currentYearMonth)
    if (period === 'Last month') return t.occurred_on.startsWith(lastYearMonth)
    if (period === 'Year to date') return t.occurred_on.startsWith(currentYear)
    return true
  })

  // Budgets whose period includes today
const currentBudgets = budgets.filter((b) =>
  isCurrentPeriod(b.period_start, b.period_end),
)

const {
  income,
  spending,
  netCashFlow,
  savingsRate,
  totalBudgetLimit,
  budgetSpentPercent,
  availableToSpend,
} = calculateDashboardMetrics(
  filteredTransactions,
  currentBudgets,
)

const budgetRingBackground = buildBudgetRing(
  currentBudgets,
  totalBudgetLimit,
)

  // Active saving goals
  const activeGoals = goals.filter((g) => g.status !== 'CANCELLED')
  const goalColors = ['lime', 'coral', 'sky']

  const generalTips = buildGeneralTips({
    income,
    spending,
    savingsRate,
    currentBudgets,
    activeGoals,
  })

  // Recent transactions (newest 5)
  const recentTransactions = transactions.slice(0, 5)

  // Format greeting
  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
  const todayFormatted = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  })

  // Format net cash flow into dollars and cents
  const netParts = money(netCashFlow).split('.')
  const netDollars = netParts[0]
  const netCents = netParts[1] ? `.${netParts[1]}` : ''

  if (loading) {
    return (
      <section className="panel">
        <Loading what="your dashboard" />
      </section>
    )
  }

  return (
    <>
      {/* Header */}
      <header className="page-header" style={{ marginBottom: '8px' }}>
        <p className="mono-tag">{todayFormatted}</p>
        <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
          <h1>
            {greeting}, {nameOf(user)}<span className="dot-accent">.</span>
          </h1>
        </div>
      </header>

      {error && <ErrorNote message={error} onRetry={loadDashboard} />}

      {/* Action / Period Filter Bar */}
      <div className="action-bar">
        <div className="period-pill-group">
          {['This month', 'Last month', 'Year to date', 'All time'].map((item) => (
            <button
              key={item}
              type="button"
              className={`period-pill ${period === item ? 'active' : ''}`}
              onClick={() => setPeriod(item)}
            >
              {item}
            </button>
          ))}
        </div>

        <Link
          to="/transactions"
          className="button ghost"
          style={{
            textDecoration: 'none',
            fontSize: '13px',
            padding: '7px 12px',
            borderRadius: '10px',
            background: 'var(--surface)',
          }}
        >
          <IconPlus size={15} /> Add transaction
        </Link>
      </div>

      {/* Hero Dual Bento Cards */}
      <section className="hero-bento-grid">
        {/* Card 1: Ink Net Cash Flow */}
        <div className="bento-ink-card">
          <div className="bento-ink-top">
            <div>
              <p className="mono-tag" style={{ color: 'var(--ink-muted)' }}>
                Net Cash Flow ({period.toLowerCase()})
              </p>
              <p className="bento-amount-large">
                {netDollars}
                <span className="bento-amount-decimals">{netCents}</span>
              </p>
            </div>
          </div>

          <div className="bento-ink-metrics">
            <div>
              <div className="bento-metric-label">
                <IconArrowUpRight size={15} style={{ color: 'var(--lime)' }} />
                <span>Income</span>
              </div>
              <p className="bento-metric-value">{money(income)}</p>
            </div>

            <div>
              <div className="bento-metric-label">
                <IconArrowDownLeft size={15} style={{ color: 'var(--coral-soft)' }} />
                <span>Spending</span>
              </div>
              <p className="bento-metric-value">{money(spending)}</p>
            </div>

            <div>
              <div className="bento-metric-label">
                <span>Savings rate</span>
              </div>
              <p className="bento-metric-value" style={{ color: 'var(--lime)' }}>
                {savingsRate}%
              </p>
            </div>
          </div>
        </div>

        {/* Card 2: Lime Available to Spend */}
        {/* Card 2: Monthly Budget */}
        <div className="bento-lime-card">
          <div className="bento-lime-top">
            <div>
              <p className="mono-tag" style={{ color: '#59620c' }}>
                Left to spend this month
              </p>

              <p className="bento-lime-amount">
                {money(availableToSpend)}
              </p>
            </div>

            <div
              className="budget-ring"
              style={{ background: budgetRingBackground }}
              aria-label={`${budgetSpentPercent}% of monthly budget spent`}
              role="img"
            >
              <div className="budget-ring-inner">
                <strong>{budgetSpentPercent}%</strong>
                <span>spent</span>
              </div>
            </div>
          </div>

          <div className="bento-lime-bottom">
            <div className="budget-ring-legend">
              {currentBudgets.slice(0, 5).map((budget, index) => (
                <div key={budget.id} className="budget-ring-legend-item">
                  <span
                    className="budget-ring-dot"
                    style={{ background: getBudgetColor(index) }}
                  />
                  <span>{budget.category}</span>
                </div>
              ))}
            </div>

            <div className="budget-limit-line">
              <span>Monthly budget</span>
              <span>
                {totalBudgetLimit > 0
                  ? money(totalBudgetLimit)
                  : 'No limit set'}
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* General Tips (MS-109) */}
      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">General tips</p>
            <h2>Money habits</h2>
          </div>
        </div>

        <ul className="tips-list">
          {generalTips.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      </section>

      {/* Middle Row: Analysis, Forecast & Goals */}
      <section className="analysis-bento-grid">
        {/* Left Column: Spending Insights, Estimate, and Charts */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <SpendingSummaryCard
            summary={spendingSummary}
            loading={summaryLoading}
            error={summaryError}
          />

          <SpendingEstimateCard
            estimate={estimate}
            loading={estimateLoading}
            error={estimateError}
          />

          <DashboardCharts transactions={filteredTransactions} />
        </div>

        {/* Right Column: Saving Goals & Budgets Overview */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          {/* Saving Goals Widget */}
          <div className="panel">
            <div className="panel-head">
              <div className="panel-title-group">
                <p className="mono-tag">Progress</p>
                <h2>Saving goals</h2>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Link to="/goals" className="button ghost small">
                  <IconPlus size={13} /> New goal
                </Link>
                <Link to="/goals" className="widget-header-link">
                  View all
                </Link>
              </div>
            </div>

            {activeGoals.length === 0 ? (
              <Empty
                message="No saving goals yet."
                hint="Set one to track what you are saving toward."
                action={
                  <Link to="/goals" className="button ghost small">
                    <IconPlus size={13} /> Set a goal
                  </Link>
                }
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {activeGoals.slice(0, 3).map((goal, idx) => {
                  const percent = Math.min(100, Math.round(Number(goal.progress_percent ?? 0)))
                  const toneColor = goalColors[idx % goalColors.length]
                  return (
                    <div key={goal.id} className="kanso-goal-item">
                      <div className="kanso-goal-header">
                        <span>{goal.name}</span>
                        <span className="mono-tag" style={{ color: 'var(--text-h)' }}>
                          {percent}%
                        </span>
                      </div>
                      <div className="kanso-goal-track">
                        <div
                          className={`kanso-goal-fill ${toneColor}`}
                          style={{ width: `${percent}%` }}
                        />
                      </div>
                      <div className="kanso-goal-footer">
                        <span>{money(goal.saved_amount)} saved</span>
                        <span>of {money(goal.target_amount)}</span>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* Active Budgets Widget */}
          <div className="panel">
            <div className="panel-head">
              <div className="panel-title-group">
                <p className="mono-tag">Guards</p>
                <h2>Budgets this month</h2>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Link to="/budgets" className="button ghost small">
                  <IconPlus size={13} /> New budget
                </Link>
                <Link to="/budgets" className="widget-header-link">
                  View all
                </Link>
              </div>
            </div>

            {currentBudgets.length === 0 ? (
              <Empty
                message="No budgets for this month."
                hint="Set a limit on a category to see how much is left."
                action={
                  <Link to="/budgets" className="button ghost small">
                    <IconPlus size={13} /> Create budget limit
                  </Link>
                }
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                {currentBudgets.slice(0, 3).map((b) => {
                  const percent = Math.min(100, Math.round(Number(b.spent_percent ?? 0)))
                  return (
                    <div key={b.id} className="kanso-goal-item">
                      <div className="kanso-goal-header">
                        <span>{b.category}</span>
                        <span className={`badge ${alertClass(b.alert_status)}`}>
                          {alertLabel(b.alert_status)}
                        </span>
                      </div>
                      <div className="kanso-goal-track">
                        <div
                          className="kanso-goal-fill"
                          style={{
                            width: `${percent}%`,
                            background: b.alert_status === 'OK' ? 'var(--ink)' : b.alert_status === 'WARNING' ? 'var(--warn)' : 'var(--danger)',
                          }}
                        />
                      </div>
                      <div className="kanso-goal-footer">
                        <span>{money(b.spent_amount)} / {money(b.amount)}</span>
                        <span>{money(b.remaining_amount)} left</span>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Latest Activity Feed */}
      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Latest Activity</p>
            <h2>Recent transactions</h2>
          </div>
          <Link
            to="/transactions"
            style={{
              fontSize: '12px',
              fontWeight: 600,
              color: 'var(--text-h)',
              textDecoration: 'underline',
              textUnderlineOffset: '3px',
            }}
          >
            See all transactions
          </Link>
        </div>

        {recentTransactions.length === 0 ? (
          <Empty
            message="No transactions yet."
            hint="Add one, or import a CSV or Excel file, to see activity here."
            action={
              <Link to="/transactions" className="button ghost small">
                <IconPlus size={13} /> Add transaction
              </Link>
            }
          />
        ) : (
          <div className="activity-feed">
            {recentTransactions.map((t) => {
              const tone = getToneForCategory(t.type, t.category)
              const monogram = getMonogram(t.category)
              const isIncome = t.type === 'INCOME'

              return (
                <div key={t.id} className="activity-row">
                  <div className={`activity-icon ${tone}`}>{monogram}</div>

                  <div className="activity-content">
                    <p className="activity-title">{t.category}</p>
                    <p className="activity-meta">
                      {formatDate(t.occurred_on)}
                      {t.note ? ` · ${t.note}` : ''}
                    </p>
                  </div>

                  <p className={`activity-amount ${isIncome ? 'positive' : 'negative'}`}>
                    {isIncome ? '+' : '−'}
                    {money(t.amount)}
                  </p>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {/* Footer Tagline */}
      <p className="kanso-footer">MoneySmart / personal finance, made clear</p>
    </>
  )
}