export function calculateDashboardMetrics(transactions, budgets) {
  const income = transactions
    .filter((t) => t.type === 'INCOME')
    .reduce((sum, t) => sum + Number(t.amount), 0)

  const spending = transactions
    .filter((t) => t.type === 'EXPENSE')
    .reduce((sum, t) => sum + Number(t.amount), 0)

  const netCashFlow = income - spending

  const savingsRate =
    income > 0
      ? Math.max(
          0,
          Math.round(((income - spending) / income) * 100),
        )
      : 0

  const totalBudgetLimit = budgets.reduce(
    (sum, budget) => sum + Number(budget.amount),
    0,
  )

  const totalBudgetSpent = budgets.reduce(
    (sum, budget) => sum + Number(budget.spent_amount),
    0,
  )

  const totalBudgetRemaining = Math.max(
    0,
    totalBudgetLimit - totalBudgetSpent,
  )

  const budgetSpentPercent =
    totalBudgetLimit > 0
      ? Math.min(
          100,
          Math.round(
            (totalBudgetSpent / totalBudgetLimit) * 100,
          ),
        )
      : 0

  const availableToSpend =
    totalBudgetLimit > 0
      ? totalBudgetRemaining
      : Math.max(0, netCashFlow)

  return {
    income,
    spending,
    netCashFlow,
    savingsRate,
    totalBudgetLimit,
    totalBudgetSpent,
    totalBudgetRemaining,
    budgetSpentPercent,
    availableToSpend,
  }
}