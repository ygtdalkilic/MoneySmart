import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { api } from '../api.js'
import AsyncState from '../components/AsyncState.jsx'
import { CategoryBreakdown, TrendChart } from '../components/LazyCharts.jsx'
import { IconDownload } from '../components/Icons.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Stat from '../components/Stat.jsx'
import { savingsRate } from '../dashboardMetrics.js'
import { useLoad } from '../data.js'
import { dateRanges, formatDate, localDate, money, shortMonth } from '../format.js'
import { groupingFor, toCsv } from '../reportHelpers.js'

const GROUP_LABELS = { day: 'day', week: 'week', month: 'month' }

function periodLabel(periodStart, groupBy) {
  if (groupBy === 'month') {
    return `${shortMonth(periodStart)} ${String(periodStart).slice(2, 4)}`
  }
  return localDate(periodStart).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

function downloadCsv(filename, text) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

export default function ReportsPage() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const ranges = dateRanges()

  // Opens on this month, or on the dates in the address when another page
  // linked here (the Budgets page does).
  const [dates, setDates] = useState(() => ({
    start: params.get('start_date') || ranges[0].start,
    end: params.get('end_date') || ranges[0].end,
  }))
  const activeRange = ranges.find((r) => r.start === dates.start && r.end === dates.end)?.key

  // Bars per day for a month, per week for a quarter, per month beyond that,
  // so the chart never has three bars or three hundred.
  const groupBy = groupingFor(dates.start, dates.end)
  const validDates = dates.start && dates.end && dates.end >= dates.start

  // The report loads by itself, and again whenever the dates change. There
  // is no "View report" button to remember to press.
  const { data, loading, error, reload } = useLoad(
    () =>
      validDates
        ? api.getReport({ start_date: dates.start, end_date: dates.end, group_by: groupBy })
        : null,
    [dates.start, dates.end, groupBy],
  )

  const totals = data?.totals
  const categories = (data?.categories ?? []).map((row) => ({
    category: row.category,
    income: Number(row.income),
    spending: Number(row.spending),
    saved: Number(row.saved),
  }))
  const spendingRows = categories
    .filter((row) => row.spending > 0)
    .map((row) => ({ category: row.category, amount: row.spending }))
  const incomeRows = categories
    .filter((row) => row.income > 0)
    .sort((a, b) => b.income - a.income)
    .map((row) => ({ category: row.category, amount: row.income }))
  const trend = (data?.trend ?? []).map((row) => ({
    label: periodLabel(row.period_start, groupBy),
    income: Number(row.income),
    spending: Number(row.spending),
    saved: Number(row.saved),
  }))

  const openCategory = (category) =>
    navigate(
      `/transactions?${new URLSearchParams({
        category,
        start_date: dates.start,
        end_date: dates.end,
      })}`,
    )

  function download() {
    downloadCsv(
      `moneysmart-report-${dates.start}-to-${dates.end}.csv`,
      toCsv([
        ['Category', 'Income', 'Spending', 'Saved'],
        ...categories.map((row) => [
          row.category,
          row.income.toFixed(2),
          row.spending.toFixed(2),
          row.saved.toFixed(2),
        ]),
      ]),
    )
  }

  const leftOver = Number(totals?.net ?? 0)

  return (
    <>
      <PageHeader
        title="Reports"
        description="Where your money came from and where it went, for any dates."
        action={
          <button
            type="button"
            className="ghost"
            onClick={download}
            disabled={categories.length === 0}
          >
            <IconDownload size={14} /> Download CSV
          </button>
        }
      />

      <section className="panel">
        <div className="report-range">
          <div className="period-pill-group" role="group" aria-label="Date range">
            {ranges.map((range) => (
              <button
                key={range.key}
                type="button"
                className={`period-pill ${activeRange === range.key ? 'active' : ''}`}
                aria-pressed={activeRange === range.key}
                onClick={() => setDates({ start: range.start, end: range.end })}
              >
                {range.label}
              </button>
            ))}
          </div>
          <div className="report-dates">
            <label className="filter-group">
              <span>From</span>
              <input
                type="date"
                value={dates.start}
                onChange={(e) => setDates((d) => ({ ...d, start: e.target.value }))}
              />
            </label>
            <label className="filter-group">
              <span>To</span>
              <input
                type="date"
                value={dates.end}
                min={dates.start || undefined}
                onChange={(e) => setDates((d) => ({ ...d, end: e.target.value }))}
              />
            </label>
          </div>
        </div>

        {!validDates && (
          <p className="error">Choose a start date and an end date that is not before it.</p>
        )}

        {totals && validDates && (
          <div className="summary">
            <Stat label="Income" value={money(totals.income)} tone="positive" />
            <Stat label="Spending" value={money(totals.spending)} tone="negative" />
            <Stat
              label="Saved"
              value={money(totals.saved)}
              subtext={`${savingsRate(totals.income, totals.saved)}% of income`}
            />
            <Stat
              label="Left over"
              value={`${leftOver < 0 ? '−' : ''}${money(Math.abs(leftOver))}`}
              tone={leftOver >= 0 ? 'positive' : 'negative'}
              subtext="Income − spending − saved"
            />
          </div>
        )}
      </section>

      <AsyncState
        loading={loading && !data}
        error={error}
        isEmpty={validDates && data && categories.length === 0}
        what="the report"
        emptyMessage="No transactions in these dates."
        emptyHint={`${formatDate(dates.start)} to ${formatDate(dates.end)} has nothing recorded. Try a wider range.`}
        onRetry={reload}
      >
        {data && categories.length > 0 && (
          <>
            <section className="panel">
              <div className="panel-head">
                <h2>By {GROUP_LABELS[groupBy]}</h2>
              </div>
              <TrendChart rows={trend} height={260} />
            </section>

            <section className="dash-grid">
              <div className="panel">
                <div className="panel-head">
                  <h2>Spending by category</h2>
                </div>
                {spendingRows.length === 0 ? (
                  <p className="muted">No spending in these dates.</p>
                ) : (
                  <CategoryBreakdown rows={spendingRows} onSelect={openCategory} />
                )}
              </div>

              <div className="panel">
                <div className="panel-head">
                  <h2>Income by source</h2>
                </div>
                {incomeRows.length === 0 ? (
                  <p className="muted">No income in these dates.</p>
                ) : (
                  <CategoryBreakdown rows={incomeRows} onSelect={openCategory} />
                )}
              </div>
            </section>
          </>
        )}
      </AsyncState>
    </>
  )
}
