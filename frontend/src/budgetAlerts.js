// How a budget's alert_status is shown, in one place, so the budget cards,
// the warnings list and the dashboard all use the same words and colours.
//
// The backend decides the status (app/budgets.py):
//   OK        below the budget's own warning threshold
//   WARNING   at or past that threshold, still under the limit
//   EXCEEDED  the whole limit is spent, or more (BR7)

export const ALERT_LABELS = {
  OK: 'On track',
  WARNING: 'Near limit',
  EXCEEDED: 'Limit reached',
}

const ALERT_CLASSES = {
  OK: 'badge-ok',
  WARNING: 'badge-warning',
  EXCEEDED: 'badge-exceeded',
}

export function alertLabel(status) {
  return ALERT_LABELS[status] ?? status
}

export function alertClass(status) {
  return ALERT_CLASSES[status] ?? 'badge-ok'
}

// One sentence saying where this budget stands, used by the warnings list.
// `budget` is a row from GET /budgets or GET /budgets/warnings.
export function alertSentence(budget, money) {
  const spent = money(budget.spent_amount)
  const limit = money(budget.amount)
  const percent = Math.round(Number(budget.spent_percent ?? 0))

  if (budget.alert_status === 'EXCEEDED') {
    const over = Math.abs(Number(budget.remaining_amount ?? 0))
    return `${spent} of the ${limit} limit (${percent}%), ${money(over)} over.`
  }

  const left = money(budget.remaining_amount)
  return `${spent} of the ${limit} limit (${percent}%), ${left} left.`
}
