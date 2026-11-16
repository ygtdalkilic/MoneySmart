import { describe, expect, it } from 'vitest'
import { calculateDashboardMetrics } from './dashboardMetrics.js'

describe('dashboard numbers', () => {
  it('calculates income, spending, net and budget numbers correctly', () => {
    const transactions = [
      {
        type: 'INCOME',
        amount: '1000.00',
      },
      {
        type: 'EXPENSE',
        amount: '200.00',
      },
      {
        type: 'EXPENSE',
        amount: '100.00',
      },
    ]

    const budgets = [
      {
        amount: '500.00',
        spent_amount: '125.00',
      },
    ]

    const result = calculateDashboardMetrics(
      transactions,
      budgets,
    )

    expect(result.income).toBe(1000)
    expect(result.spending).toBe(300)
    expect(result.netCashFlow).toBe(700)
    expect(result.savingsRate).toBe(70)

    expect(result.totalBudgetLimit).toBe(500)
    expect(result.totalBudgetSpent).toBe(125)
    expect(result.totalBudgetRemaining).toBe(375)
    expect(result.budgetSpentPercent).toBe(25)

    expect(result.availableToSpend).toBe(375)
  })

  it('uses net cash flow when there are no budgets', () => {
    const transactions = [
      {
        type: 'INCOME',
        amount: '1000.00',
      },
      {
        type: 'EXPENSE',
        amount: '300.00',
      },
    ]

    const result = calculateDashboardMetrics(
      transactions,
      [],
    )

    expect(result.availableToSpend).toBe(700)
  })
})