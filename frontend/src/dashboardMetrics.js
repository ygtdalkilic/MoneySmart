// The small calculations the dashboard does itself. The sums of money all
// come from the backend (GET /reports and GET /budgets/summary); what is left
// here is choosing what to show and how to word it. Kept apart from the page
// so each one can be tested without rendering anything.

import { categoryColor } from './categories.js'
import { formatDate, money, percentOf } from './format.js'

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

// Up to two ideas worked out from the user's own numbers, shown under the
// facts above. Each one is an "if you did X, then Y" with both numbers, so
// the user can see where it comes from and still makes the choice.
// `today` is YYYY-MM-DD; it is a parameter so the tests can fix the date.
export function suggestions({ today, budgets = [], goals = [], estimate }) {
  const lines = []
  const [year, month, day] = today.split('-').map(Number)
  const daysInMonth = new Date(year, month, 0).getDate()
  const daysLeft = daysInMonth - day

  // 1. A budget still under its limit that, at this month's pace, will not
  //    stay under it. Skipped in the first days of the month, when one big
  //    shop would make any pace look alarming.
  if (day >= 5 && daysLeft > 0) {
    const onPaceToPass = budgets
      .filter((b) => b.alert_status !== 'EXCEEDED' && Number(b.amount) > 0)
      .map((b) => ({ ...b, projected: (Number(b.spent_amount) / day) * daysInMonth }))
      .filter((b) => b.projected > Number(b.amount))
      .sort((a, b) => b.projected / b.amount - a.projected / a.amount)
    const b = onPaceToPass[0]
    if (b) {
      const perDay = (Number(b.amount) - Number(b.spent_amount)) / daysLeft
      lines.push(
        `At this pace ${b.category} passes its ${money(b.amount)} budget before the month ends. Keeping to ${money(perDay)} a day for the last ${daysLeft} days would stay within it.`,
      )
    }
  }

  // The active goal with the nearest date, and what it needs each month to
  // be reached on time.
  const goal = goals
    .filter((g) => g.status === 'ACTIVE' && Number(g.target_amount) > Number(g.saved_amount))
    .sort((a, b) => a.target_date.localeCompare(b.target_date))[0]
  let perMonth = 0
  if (goal) {
    const [ty, tm] = goal.target_date.split('-').map(Number)
    const monthsLeft = Math.max(1, (ty - year) * 12 + (tm - month))
    perMonth = (Number(goal.target_amount) - Number(goal.saved_amount)) / monthsLeft
  }

  // 2. A category that jumped between the last two full months: what going
  //    back to the earlier amount would free, and how far that goes toward
  //    the goal.
  const jump = estimate?.categories?.find((c) => c.jump)
  if (jump) {
    const freed = Number(jump.jump.to) - Number(jump.jump.from)
    let line = `Bringing ${jump.category} back to ${money(jump.jump.from)} a month would free ${money(freed)} a month`
    if (goal) {
      line +=
        freed >= perMonth
          ? `, more than ${goal.name} needs each month.`
          : `, ${percentOf(freed, perMonth)}% of what ${goal.name} needs each month.`
    } else {
      line += '.'
    }
    lines.push(line)
  }

  // 3. The goal on its own: the monthly amount that reaches it on time.
  if (goal) {
    lines.push(
      `Saving ${money(perMonth)} a month would reach ${goal.name} (${money(goal.target_amount)}) by ${formatDate(goal.target_date)}.`,
    )
  }

  return lines.slice(0, 2)
}
