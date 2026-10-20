import { money, todayIso } from '../format.js'
import { Empty } from './AsyncState.jsx'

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
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Breakdown</p>
            <h2>Spending by category</h2>
          </div>
          <span className="mono-tag">{currentMonth}</span>
        </div>

        {categories.length === 0 ? (
          <Empty
            message="No spending this month."
            hint="Expenses you add this month appear here."
          />
        ) : (
          categories.map((category) => (
            <div className="chart-row" key={category.name}>
              <span style={{ fontSize: '13.5px', fontWeight: 500, color: 'var(--text-h)' }}>
                {category.name}
              </span>

              <div className="chart-track">
                <div
                  className="chart-bar"
                  style={{
                    width: `${(category.amount / maxCategory) * 100}%`,
                  }}
                />
              </div>

              <strong style={{ fontFamily: 'var(--mono)', fontSize: '13.5px', textAlign: 'right' }}>
                {money(category.amount)}
              </strong>
            </div>
          ))
        )}
      </div>

      <div className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Cash Flow</p>
            <h2>Monthly spending trend</h2>
          </div>
          <span className="mono-tag">Past 6 months</span>
        </div>

        {months.length === 0 && (
          <Empty
            message="No spending yet."
            hint="The trend needs at least one month of expenses."
          />
        )}

        {months.map((month) => (
          <div className="chart-row" key={month.month}>
            <span style={{ fontFamily: 'var(--mono)', fontSize: '12.5px', color: 'var(--muted)' }}>
              {month.month}
            </span>

            <div className="chart-track">
              <div
                className="chart-bar"
                style={{
                  width: `${(month.amount / maxMonth) * 100}%`,
                  background: 'var(--ink)',
                }}
              />
            </div>

            <strong style={{ fontFamily: 'var(--mono)', fontSize: '13.5px', textAlign: 'right' }}>
              {money(month.amount)}
            </strong>
          </div>
        ))}
      </div>
    </section>
  )
}