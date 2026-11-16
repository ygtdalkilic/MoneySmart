// How a bill's status is shown, in one place, so the Bills page groups and
// badges always use the same words and colours.
//
// The backend decides the status (app/bills.py):
//   OVERDUE   the due date has passed
//   DUE_SOON  due today, or within the bill's own "remind me" days
//   UPCOMING  further away than that
//   PAUSED    switched off by the user; never due while paused
//
// The order here is the order the groups appear on the page: what needs
// doing first is at the top.
export const BILL_GROUPS = [
  { status: 'OVERDUE', title: 'Overdue', none: 'Nothing overdue.' },
  { status: 'DUE_SOON', title: 'Due soon', none: 'Nothing due in the next few days.' },
  { status: 'UPCOMING', title: 'Upcoming', none: 'Nothing further out.' },
  { status: 'PAUSED', title: 'Paused', none: 'No paused bills.' },
]

const LABELS = {
  OVERDUE: 'Overdue',
  DUE_SOON: 'Due soon',
  UPCOMING: 'Upcoming',
  PAUSED: 'Paused',
}

// Overdue uses the warning colour; the badge also says it in words, so
// colour is never the only cue.
const CLASSES = {
  OVERDUE: 'badge-warning',
  DUE_SOON: 'badge-active',
  UPCOMING: 'badge-ok',
  PAUSED: 'badge-muted',
}

export const FREQUENCIES = [
  { value: 'WEEKLY', label: 'Every week' },
  { value: 'MONTHLY', label: 'Every month' },
  { value: 'YEARLY', label: 'Every year' },
]

export function billStatusLabel(status) {
  return LABELS[status] ?? status
}

export function billStatusClass(status) {
  return CLASSES[status] ?? 'badge-active'
}

export function frequencyLabel(value) {
  return FREQUENCIES.find((f) => f.value === value)?.label ?? value
}

// "Due today", "Due in 3 days", "2 days overdue", from days_until_due.
// A bill of type INCOME is money coming in (a salary): it is "expected" and
// "late", never "due" and "overdue".
export function dueText(days, type = 'EXPENSE') {
  const income = type === 'INCOME'
  const due = income ? 'Expected' : 'Due'
  const late = income ? 'late' : 'overdue'
  if (days === 0) return `${due} today`
  if (days === 1) return `${due} tomorrow`
  if (days > 1) return `${due} in ${days} days`
  if (days === -1) return `1 day ${late}`
  return `${-days} days ${late}`
}
