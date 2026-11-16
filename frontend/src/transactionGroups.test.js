import { describe, expect, it } from 'vitest'
import { groupByCategory } from './transactionGroups.js'

describe('By Category view', () => {
  it('keeps Other income and Other spending in separate groups', () => {
    const groups = groupByCategory([
      { id: 1, type: 'INCOME', category: 'Other', amount: '100.00' },
      { id: 2, type: 'EXPENSE', category: 'Other', amount: '30.00' },
      { id: 3, type: 'EXPENSE', category: 'Other', amount: '20.00' },
    ])

    expect(groups.map((g) => [g.type, g.name, g.total])).toEqual([
      ['INCOME', 'Other', 100],
      ['EXPENSE', 'Other', 50],
    ])
  })

  it('still puts one category of one type in one group', () => {
    const groups = groupByCategory([
      { id: 1, type: 'EXPENSE', category: 'Dining', amount: '12.50' },
      { id: 2, type: 'EXPENSE', category: 'Dining', amount: '7.50' },
    ])

    expect(groups).toHaveLength(1)
    expect(groups[0].total).toBe(20)
    expect(groups[0].transactions).toHaveLength(2)
  })
})
