// Groups a list of transactions (already newest first) under one heading per
// day, keeping their order. The list then reads like a bank statement: a
// date, then what happened that day.
export function groupByDay(transactions) {
  const days = []
  for (const t of transactions) {
    const last = days[days.length - 1]
    if (last && last.date === t.occurred_on) {
      last.transactions.push(t)
    } else {
      days.push({ date: t.occurred_on, transactions: [t] })
    }
  }
  return days
}
