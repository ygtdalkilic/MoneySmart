// How a goal's status is shown, in one place. The database stores capital
// words (ACTIVE, PAUSED, ...); people read "Active", "Paused".
const LABELS = {
  ACTIVE: 'Active',
  PAUSED: 'Paused',
  ACHIEVED: 'Achieved',
  CANCELLED: 'Cancelled',
}

export function goalStatusLabel(status) {
  return LABELS[status] ?? status
}

// The order goals appear in: the ones being saved for first, nearest target
// date first, then paused, then finished ones.
const ORDER = { ACTIVE: 0, PAUSED: 1, ACHIEVED: 2, CANCELLED: 3 }

export function inDisplayOrder(goals) {
  return [...goals].sort(
    (a, b) =>
      ORDER[a.status] - ORDER[b.status] ||
      String(a.target_date).localeCompare(String(b.target_date)),
  )
}

// What it takes to reach the goal on time: the amount still to save, spread
// over the months left (a part month counts as one, so the figure is never
// too low). Null when there is nothing left to save or the date has passed.
export function monthlyPlan(remaining, daysLeft) {
  if (remaining <= 0 || daysLeft <= 0) return null
  const months = Math.max(1, Math.ceil(daysLeft / 30))
  return { months, perMonth: remaining / months }
}
