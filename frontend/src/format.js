const currency = new Intl.NumberFormat('en-CA', {
  style: 'currency',
  currency: 'CAD',
})

// NUMERIC columns can arrive as numbers or strings depending on serialization.
export function money(value) {
  return currency.format(Number(value ?? 0))
}

// Parse YYYY-MM-DD as a local date; `new Date('2027-06-30')` would be UTC
// midnight and can display as the previous day.
export function localDate(value) {
  const [y, m, d] = String(value).slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function formatDate(value) {
  if (!value) return '—'
  return localDate(value).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

export function daysUntil(value) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((localDate(value) - today) / 86_400_000)
}

// Today as YYYY-MM-DD in local time. Transactions can't be dated later than
// this (the backend rejects future dates).
export function todayIso() {
  return isoDate(new Date())
}

// The backend requires target_date to be strictly after today.
export function tomorrowIso() {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  return isoDate(d)
}

function isoDate(d) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

// First and last day of the current month, the default budget period.
export function currentMonthRange() {
  const now = new Date()
  return {
    start: isoDate(new Date(now.getFullYear(), now.getMonth(), 1)),
    end: isoDate(new Date(now.getFullYear(), now.getMonth() + 1, 0)),
  }
}

// A budget covers a calendar month, named "2026-11" the way the API wants it.
export function monthKey(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

export function currentMonthKey() {
  return monthKey()
}

// The month before this one, e.g. "2026-10" in November.
export function previousMonthKey() {
  const now = new Date()
  return monthKey(new Date(now.getFullYear(), now.getMonth() - 1, 1))
}

// "2026-11" -> "November 2026", for anything the reader sees.
export function monthKeyLabel(key) {
  const [year, month] = String(key).split('-').map(Number)
  return new Date(year, month - 1, 1).toLocaleDateString(undefined, {
    month: 'long',
    year: 'numeric',
  })
}

// The months a budget may be set for: a year back and a year forward, newest
// first. A fixed list means a month can only ever be picked, never typed, so
// a budget cannot be created for a half-month or a year in the wrong century.
// `include` adds a month that falls outside the window, so editing an old
// budget still shows its own month.
export function selectableMonths(include) {
  const now = new Date()
  const keys = []
  for (let offset = 12; offset >= -12; offset -= 1) {
    keys.push(monthKey(new Date(now.getFullYear(), now.getMonth() - offset, 1)))
  }
  if (include && !keys.includes(include)) {
    keys.push(include)
    keys.sort().reverse()
  }
  return keys.map((key) => ({ key, label: monthKeyLabel(key) }))
}

// "September 2026" for a whole calendar month, otherwise "Sep 1 – Sep 14, 2026".
export function periodLabel(start, end) {
  const s = localDate(start)
  const e = localDate(end)
  const lastOfMonth = new Date(s.getFullYear(), s.getMonth() + 1, 0)
  if (s.getDate() === 1 && e.getTime() === lastOfMonth.getTime()) {
    return s.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })
  }
  return `${formatDate(start)} – ${formatDate(end)}`
}

export function isCurrentPeriod(start, end) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return localDate(start) <= today && today <= localDate(end)
}

// "2026-11" moved by a number of months: shiftMonth("2026-11", -1) is "2026-10".
export function shiftMonth(key, by) {
  const [year, month] = String(key).split('-').map(Number)
  return monthKey(new Date(year, month - 1 + by, 1))
}

// First and last day of a month key, as YYYY-MM-DD.
export function monthRange(key) {
  const [year, month] = String(key).split('-').map(Number)
  return {
    start: isoDate(new Date(year, month - 1, 1)),
    end: isoDate(new Date(year, month, 0)),
  }
}

// The date ranges offered as one-press shortcuts on Transactions, Reports
// and the dashboard. `now` can be passed in so the tests do not depend on
// the day they run.
export function dateRanges(now = new Date()) {
  const y = now.getFullYear()
  const m = now.getMonth()
  const day = (offset) => isoDate(new Date(y, m, now.getDate() + offset))
  const first = (monthOffset) => isoDate(new Date(y, m + monthOffset, 1))
  const last = (monthOffset) => isoDate(new Date(y, m + monthOffset + 1, 0))
  return [
    { key: 'this-month', label: 'This month', start: first(0), end: last(0) },
    { key: 'last-month', label: 'Last month', start: first(-1), end: last(-1) },
    { key: 'last-30', label: 'Last 30 days', start: day(-29), end: day(0) },
    { key: 'last-3-months', label: 'Last 3 months', start: first(-2), end: last(0) },
    { key: 'this-year', label: 'This year', start: `${y}-01-01`, end: `${y}-12-31` },
  ]
}

// "Nov" for a chart axis, from "2026-11-01" or "2026-11".
export function shortMonth(value) {
  return localDate(`${String(value).slice(0, 7)}-01`).toLocaleDateString(undefined, {
    month: 'short',
  })
}

// A share of a total as a whole percent, 0 when there is no total.
export function percentOf(part, total) {
  const whole = Number(total)
  return whole > 0 ? Math.round((Number(part) / whole) * 100) : 0
}

// Money without cents, for chart axes and tight spaces: "$1,830".
const wholeDollars = new Intl.NumberFormat('en-CA', {
  style: 'currency',
  currency: 'CAD',
  maximumFractionDigits: 0,
})

export function moneyShort(value) {
  return wholeDollars.format(Number(value ?? 0))
}
