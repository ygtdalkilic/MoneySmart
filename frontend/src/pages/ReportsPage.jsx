import { useState } from 'react'

import { api } from '../api.js'
import PageHeader from '../components/PageHeader.jsx'
import { currentMonthRange, formatDate, money } from '../format.js'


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
  const [groupBy, setGroupBy] = useState('month')

  const [rows, setRows] = useState([])
  const [trend, setTrend] = useState([])
  const [totals, setTotals] = useState({
    income: 0,
    spending: 0,
    net: 0,
  })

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
      const report = await api.getReport({
        start_date: startDate,
        end_date: endDate,
        group_by: groupBy,
      })

      setRows(
        report.categories.map((row) => ({
          ...row,
          income: Number(row.income),
          spending: Number(row.spending),
          net: Number(row.net),
        })),
      )

      setTrend(
        report.trend.map((row) => ({
          ...row,
          income: Number(row.income),
          spending: Number(row.spending),
          net: Number(row.net),
        })),
      )

      setTotals({
        income: Number(report.totals.income),
        spending: Number(report.totals.spending),
        net: Number(report.totals.net),
      })

      setHasRun(true)
    } catch (err) {
      setRows([])
      setTrend([])
      setTotals({
        income: 0,
        spending: 0,
        net: 0,
      })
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


  return (
    <>
      <PageHeader
        title="Reports"
        description="View totals by category and spending trends over time."
      />

      <section className="panel">
        <h2>Report options</h2>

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

          <label>
            Group trend by
            <select
              value={groupBy}
              onChange={(e) => setGroupBy(e.target.value)}
            >
              <option value="day">Day</option>
              <option value="week">Week</option>
              <option value="month">Month</option>
            </select>
          </label>

          <button type="submit" disabled={loading}>
            {loading ? 'Loading…' : 'View report'}
          </button>
        </form>

        {error && <p className="error">{error}</p>}
      </section>

      {hasRun && (
        <>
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

            <div className="summary">
              <div className="stat-card">
                <span className="stat-card-label">Income</span>
                <span className="stat-card-value">
                  {money(totals.income)}
                </span>
              </div>

              <div className="stat-card">
                <span className="stat-card-label">Spending</span>
                <span className="stat-card-value">
                  {money(totals.spending)}
                </span>
              </div>

              <div className="stat-card">
                <span className="stat-card-label">Net</span>
                <span className="stat-card-value">
                  {money(totals.net)}
                </span>
              </div>
            </div>

            {rows.length === 0 ? (
              <p className="empty">
                No transactions found in this date range.
              </p>
            ) : (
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
            )}
          </section>

          <section className="panel">
            <div className="panel-head">
              <h2>
                Trend by {groupBy}
              </h2>
            </div>

            {trend.length === 0 ? (
              <p className="empty">
                No trend data found in this date range.
              </p>
            ) : (
              <div className="report-table-wrap">
                <table className="report-table">
                  <thead>
                    <tr>
                      <th>Period</th>
                      <th>Income</th>
                      <th>Spending</th>
                      <th>Net</th>
                    </tr>
                  </thead>

                  <tbody>
                    {trend.map((row) => (
                      <tr key={row.period_start}>
                        <td>{formatDate(row.period_start)}</td>
                        <td>{money(row.income)}</td>
                        <td>{money(row.spending)}</td>
                        <td>{money(row.net)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </>
  )
}