// Groups transactions for the "By Category" view on the Transactions page,
// biggest total first.
//
// A group is one category AND one type. "Other" is on both the income and
// the expense list (MS-052), so grouping by the name alone used to put
// "Other" income and "Other" spending in one group: their amounts were added
// together and shown with the sign of whichever came first.
export function groupByCategory(transactions) {
  const groups = {}
  for (const t of transactions) {
    const name = t.category || 'Uncategorized'
    const key = `${t.type}-${name}`
    if (!groups[key]) {
      groups[key] = { name, type: t.type, total: 0, transactions: [] }
    }
    groups[key].transactions.push(t)
    groups[key].total += Number(t.amount)
  }
  return Object.values(groups).sort((a, b) => b.total - a.total)
}
