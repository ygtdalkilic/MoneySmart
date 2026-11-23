// The small calculations the dashboard does itself. The sums of money all
// come from the backend (GET /reports and GET /budgets/summary); what is left
// here is choosing what to show and how to word it. Kept apart from the page
// so each one can be tested without rendering anything.

import { categoryColor } from './categories.js'
import { money, percentOf } from './format.js'

// Of every dollar that came in, how many cents were put into savings.
// Saving more makes this go up. (It used to be worked out as
// (income - every expense) / income, where savings counted as an expense, so
// saving more made it go down.)
export function savingsRate(income, saved) {
  return percentOf(saved, income)
}

// Budgets with the most-used first, so the one that is over its limit is the
// first thing seen, not hidden below the fold of a three-row widget.
export function byMostUsed(budgets) {
  return [...budgets].sort(
    (a, b) => Number(b.spent_percent ?? 0) - Number(a.spent_percent ?? 0),
  )
}

// The budget ring: one slice per budget, sized by how much of the month's
// total limit that budget has used, coloured by its category. A budget that
// is over its limit only fills its own share, so one runaway category cannot
// make the ring claim the other budgets are spent too.
export function ringSlices(budgets) {
  const totalLimit = budgets.reduce((sum, b) => sum + Number(b.amount), 0)
  if (totalLimit <= 0) return []
  return budgets.map((b) => ({
    category: b.category,
    color: categoryColor(b.category),
    share: Math.min(Number(b.spent_amount), Number(b.amount)) / totalLimit,
  }))
}

// CSS for the ring: a conic gradient with one stop pair per slice.
export function ringBackground(slices) {
  let turn = 0
  const stops = slices.map((slice) => {
    const from = turn
    turn += slice.share * 360
    return `${slice.color} ${from}deg ${turn}deg`
  })
  if (turn < 360) stops.push(`var(--track) ${turn}deg 360deg`)
  return `conic-gradient(${stops.join(', ')})`
}

// Bills worth showing on the dashboard: overdue first, then due soon, then
// the next few coming up, so the widget is never empty when bills exist.
const BILL_ORDER = { OVERDUE: 0, DUE_SOON: 1, UPCOMING: 2 }

export function billsToShow(bills, limit = 4) {
  return bills
    .filter((bill) => bill.status in BILL_ORDER)
    .sort(
      (a, b) =>
        BILL_ORDER[a.status] - BILL_ORDER[b.status] ||
        a.days_until_due - b.days_until_due,
    )
    .slice(0, limit)
}

// What is still due before the month ends: expense bills that are active and
// due on or before the last day of this month (overdue ones included).
export function dueThisMonth(bills, monthEnd) {
  return bills
    .filter(
      (bill) =>
        bill.type === 'EXPENSE' &&
        bill.status !== 'PAUSED' &&
        bill.next_due_on <= monthEnd,
    )
    .reduce((sum, bill) => sum + Number(bill.amount), 0)
}

// Up to three observations about this month, most useful first (MS-109).
// Every line states a fact with its numbers. None of them tells the user
// what to do: the app describes, the user decides.
export function insights({ totals, categories = [], budgets = [], estimate }) {
  const lines = []

  const over = byMostUsed(budgets).filter((b) => b.alert_status === 'EXCEEDED')
  for (const b of over.slice(0, 1)) {
    lines.push(
      `${b.category} is ${money(Math.abs(Number(b.remaining_amount)))} over its ${money(b.amount)} budget.`,
    )
  }

  const jump = estimate?.categories?.find((c) => c.jump)
  if (jump) {
    lines.push(
      `${jump.category} went from ${money(jump.jump.from)} to ${money(jump.jump.to)} between the last two full months.`,
    )
  }

  const spending = Number(totals?.spending ?? 0)
  const biggest = categories.find((c) => Number(c.spending) > 0)
  if (biggest && spending > 0) {
    lines.push(
      `${biggest.category} is the largest expense: ${money(biggest.spending)}, ${percentOf(biggest.spending, spending)}% of spending.`,
    )
  }

  const income = Number(totals?.income ?? 0)
  const saved = Number(totals?.saved ?? 0)
  if (income > 0 && saved > 0) {
    lines.push(
      `${money(saved)} went into savings, ${savingsRate(income, saved)}% of income.`,
    )
  } else if (income > 0 && spending > income) {
    lines.push(
      `Spending is ${money(spending - income)} above income for this period.`,
    )
  }

  return lines.slice(0, 3)
}
