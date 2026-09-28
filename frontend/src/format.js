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

// The backend requires target_date to be strictly after today.
export function tomorrowIso() {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
