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
