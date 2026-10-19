import { useEffect, useState } from 'react'

import { api } from '../api.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import PageHeader from '../components/PageHeader.jsx'
import Stat from '../components/Stat.jsx'
import { formatDate, isCurrentPeriod, money, todayIso } from '../format.js'
import DashboardCharts from '../components/DashboardCharts.jsx'
import SpendingEstimateCard from '../components/SpendingEstimateCard.jsx'
import SpendingSummaryCard from '../components/SpendingSummaryCard.jsx'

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

  useEffect(() => {
    async function loadDashboard() {
      try {
        setLoading(true)
        setError(null)

        const [txns, userBudgets, userGoals] = await Promise.all([
          api.listTransactions(),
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
    }

    loadDashboard()
  }, [])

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

  const currentMonth = todayIso().slice(0, 7)

  // Transactions from this calendar month
  const monthTransactions = transactions.filter((t) =>
    t.occurred_on.startsWith(currentMonth),
  )

  const income = monthTransactions
    .filter((t) => t.type === 'INCOME')
    .reduce((sum, t) => sum + Number(t.amount), 0)

  const spending = monthTransactions
    .filter((t) => t.type === 'EXPENSE')
    .reduce((sum, t) => sum + Number(t.amount), 0)

  // Budgets whose period includes today
  const currentBudgets = budgets.filter((b) =>
    isCurrentPeriod(b.period_start, b.period_end),
  )

  // Any WARNING or EXCEEDED budget
  const warningCount = currentBudgets.filter(
    (b) => b.alert_status !== 'OK',
  ).length

  // Active/non-cancelled saving goals
  const activeGoals = goals.filter((g) => g.status !== 'CANCELLED')

  // Backend already returns transactions newest first
  const recentTransactions = transactions.slice(0, 5)

  if (loading) {
    return <p>Loading dashboard…</p>
  }

  return (
    <>
      <PageHeader
        title="Dashboard"
        description={`Welcome back, ${nameOf(user)}.`}
      />

      {error && <p className="error">{error}</p>}

      <section className="panel">
        <h2>This month</h2>

        <div className="summary">
          <Stat label="Income" value={money(income)} />
          <Stat label="Spending" value={money(spending)} />
          <Stat label="Net" value={money(income - spending)} />
          <Stat label="Warnings" value={warningCount} />
        </div>
      </section>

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

      <DashboardCharts transactions={transactions} />

      <section className="panel">
        <h2>Budgets</h2>

        {currentBudgets.length === 0 ? (
          <p className="empty">No budgets for this month.</p>
        ) : (
          <div className="goal-grid">
            {currentBudgets.map((budget) => (
              <article key={budget.id} className="goal-card">
                <h3>{budget.category}</h3>

                <p>
                  {money(budget.spent_amount)} / {money(budget.amount)}
                </p>

                <p className="muted">
                  {budget.spent_percent}% used ·{' '}
                  {money(budget.remaining_amount)} remaining
                </p>

                <span className={`badge badge-${budget.alert_status.toLowerCase()}`}>
                  {budget.alert_status}
                </span>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Saving goals</h2>

        {activeGoals.length === 0 ? (
          <p className="empty">No active saving goals.</p>
        ) : (
          <div className="goal-grid">
            {activeGoals.slice(0, 3).map((goal) => (
              <article key={goal.id} className="goal-card">
                <h3>{goal.name}</h3>

                <p>
                  {money(goal.saved_amount)} / {money(goal.target_amount)}
                </p>

                <p className="muted">
                  {goal.progress_percent}% complete
                </p>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Latest transactions</h2>

        {recentTransactions.length === 0 ? (
          <p className="empty">No transactions yet.</p>
        ) : (
          recentTransactions.map((t) => (
            <div key={t.id} className="dashboard-transaction">
              <div>
                <strong>{t.category}</strong>
                <p className="muted small">{formatDate(t.occurred_on)}</p>
              </div>

              <strong>
                {t.type === 'INCOME' ? '+' : '−'}
                {money(t.amount)}
              </strong>
            </div>
          ))
        )}
      </section>
    </>
  )
}