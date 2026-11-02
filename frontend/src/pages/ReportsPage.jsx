import { useState } from 'react'

import { api } from '../api.js'
import PageHeader from '../components/PageHeader.jsx'
import { currentMonthRange, money } from '../format.js'


function csvValue(value) {
  const text = String(value ?? '')

  if (text.includes(',') || text.includes('"') || text.includes('\n')) {
    return `"${text.replaceAll('"', '""')}"`
  }

  return text
}


export default function ReportsPage() {
  const currentMonth = currentMonthRange()

  const [startDate, setStartDate] = useState(currentMonth.start)
  const [endDate, setEndDate] = useState(currentMonth.end)
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [hasRun, setHasRun] = useState(false)


  async function runReport(event) {
    event.preventDefault()

    if (endDate < startDate) {
      setError('End date cannot be before start date.')
      return
    }

    setLoading(true)
    setError(null)

    try {
      // Existing API already filters to the logged-in user's transactions.
      const transactions = await api.listTransactions({
        start_date: startDate,
        end_date: endDate,
      })

      const categories = new Map()

      // Add all transactions together by category.
      for (const transaction of transactions) {
        const category = transaction.category

        if (!categories.has(category)) {
          categories.set(category, {
            category,
            income: 0,
            spending: 0,
          })
        }

        const row = categories.get(category)

        if (transaction.type === 'INCOME') {
          row.income += Number(transaction.amount)
        } else {
          row.spending += Number(transaction.amount)
        }
      }

      const result = [...categories.values()]
        .map((row) => ({
          ...row,
          net: row.income - row.spending,
        }))
        .sort((a, b) => b.spending - a.spending)

      setRows(result)
      setHasRun(true)
    } catch (err) {
      setRows([])
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }


  function downloadCsv() {
    const csvRows = [
      ['Category', 'Income', 'Spending', 'Net'],
      ...rows.map((row) => [
        row.category,
        row.income.toFixed(2),
        row.spending.toFixed(2),
        row.net.toFixed(2),
      ]),
    ]

    const csv = csvRows
      .map((row) => row.map(csvValue).join(','))
      .join('\n')

    const blob = new Blob([csv], {
      type: 'text/csv;charset=utf-8',
    })

    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')

    link.href = url
    link.download = `moneysmart-report-${startDate}-to-${endDate}.csv`

    document.body.appendChild(link)
    link.click()
    link.remove()

    setTimeout(() => URL.revokeObjectURL(url), 0)
  }


  const totalIncome = rows.reduce(
    (sum, row) => sum + row.income,
    0,
  )

  const totalSpending = rows.reduce(
    (sum, row) => sum + row.spending,
    0,
  )


  return (
    <>
      <PageHeader
        title="Reports"
        description="View income and spending totals by category."
      />

      <section className="panel">
        <h2>Date range</h2>

        <form className="report-filters" onSubmit={runReport}>
          <label>
            Start date
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              required
            />
          </label>

          <label>
            End date
            <input
              type="date"
              value={endDate}
              min={startDate}
              onChange={(e) => setEndDate(e.target.value)}
              required
            />
          </label>

          <button type="submit" disabled={loading}>
            {loading ? 'Loading…' : 'View report'}
          </button>
        </form>

        {error && <p className="error">{error}</p>}
      </section>

      {hasRun && (
        <section className="panel">
          <div className="panel-head">
            <h2>Totals by category</h2>

            <button
              type="button"
              className="ghost"
              onClick={downloadCsv}
              disabled={rows.length === 0}
            >
              Download CSV
            </button>
          </div>

          {rows.length === 0 ? (
            <p className="empty">
              No transactions found in this date range.
            </p>
          ) : (
            <>
              <div className="summary">
                <div className="stat-card">
                  <span className="stat-card-label">Income</span>
                  <span className="stat-card-value">
                    {money(totalIncome)}
                  </span>
                </div>

                <div className="stat-card">
                  <span className="stat-card-label">Spending</span>
                  <span className="stat-card-value">
                    {money(totalSpending)}
                  </span>
                </div>

                <div className="stat-card">
                  <span className="stat-card-label">Net</span>
                  <span className="stat-card-value">
                    {money(totalIncome - totalSpending)}
                  </span>
                </div>
              </div>

              <div className="report-table-wrap">
                <table className="report-table">
                  <thead>
                    <tr>
                      <th>Category</th>
                      <th>Income</th>
                      <th>Spending</th>
                      <th>Net</th>
                    </tr>
                  </thead>

                  <tbody>
                    {rows.map((row) => (
                      <tr key={row.category}>
                        <td>{row.category}</td>
                        <td>{money(row.income)}</td>
                        <td>{money(row.spending)}</td>
                        <td>{money(row.net)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}
    </>
  )
}