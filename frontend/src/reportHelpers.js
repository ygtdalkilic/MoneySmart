import { localDate } from './format.js'

const DAY_MS = 86_400_000

// How to group the trend for a range of dates: by day up to about a month,
// by week up to about a quarter, by month beyond that. Keeps the chart
// between a handful and a few dozen bars whatever the range.
export function groupingFor(start, end) {
  const days = Math.round((localDate(end) - localDate(start)) / DAY_MS) + 1
  if (!(days > 0)) return 'month'
  if (days <= 31) return 'day'
  if (days <= 93) return 'week'
  return 'month'
}

// One CSV cell. A value with a comma, a quote or a line break is wrapped in
// quotes, with quotes inside it doubled, which is what spreadsheets expect.
function csvCell(value) {
  const text = String(value ?? '')
  if (/[",\n]/.test(text)) return `"${text.replaceAll('"', '""')}"`
  return text
}

// Rows of cells -> the text of a CSV file.
export function toCsv(rows) {
  return rows.map((row) => row.map(csvCell).join(',')).join('\n')
}
