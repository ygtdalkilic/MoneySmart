import { money, todayIso } from '../format.js'

export default function DashboardCharts({ transactions }) {
  const currentMonth = todayIso().slice(0, 7)

  // -------------------------
  // Spending by category
  // -------------------------

  const categoryTotals = {}

  for (const t of transactions) {
    if (
      t.type === 'EXPENSE' &&
      t.occurred_on.startsWith(currentMonth)
    ) {
      categoryTotals[t.category] =
        (categoryTotals[t.category] || 0) + Number(t.amount)
    }
  }

  const categories = Object.entries(categoryTotals)
    .map(([name, amount]) => ({ name, amount }))
    .sort((a, b) => b.amount - a.amount)

  const maxCategory = Math.max(
    ...categories.map((c) => c.amount),
    1,
  )

  // -------------------------
  // Spending by month
  // -------------------------

  const monthTotals = {}

  for (const t of transactions) {
    if (t.type === 'EXPENSE') {
      const month = t.occurred_on.slice(0, 7)

      monthTotals[month] =
        (monthTotals[month] || 0) + Number(t.amount)
    }
  }

  const months = Object.entries(monthTotals)
    .sort(([a], [b]) => a.localeCompare(b))
    .slice(-6)
    .map(([month, amount]) => ({ month, amount }))

  const maxMonth = Math.max(
    ...months.map((m) => m.amount),
    1,
  )

  return (
    <section className="dashboard-charts">
      <div className="panel">
        <h2>Spending by category</h2>

        {categories.length === 0 ? (
          <p className="empty">No spending this month.</p>
        ) : (
          categories.map((category) => (
            <div className="chart-row" key={category.name}>
              <span>{category.name}</span>

              <div className="chart-track">
                <div
                  className="chart-bar"
                  style={{
                    width: `${(category.amount / maxCategory) * 100}%`,
                  }}
                />
              </div>

              <strong>{money(category.amount)}</strong>
            </div>
          ))
        )}
      </div>

      <div className="panel">
        <h2>Monthly spending trend</h2>

        {months.length === 0 && (
          <p className="empty">No spending recorded yet.</p>
        )}

        {months.map((month) => (
          <div className="chart-row" key={month.month}>
            <span>{month.month}</span>

            <div className="chart-track">
              <div
                className="chart-bar"
                style={{
                  width: `${(month.amount / maxMonth) * 100}%`,
                }}
              />
            </div>

            <strong>{money(month.amount)}</strong>
          </div>
        ))}
      </div>
    </section>
  )
}