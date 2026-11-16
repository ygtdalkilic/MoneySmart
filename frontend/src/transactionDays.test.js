import { describe, expect, it } from 'vitest'
import { groupByDay } from './transactionDays.js'

describe('groupByDay', () => {
  it('puts rows of the same day under one heading, in the order given', () => {
    const rows = [
      { id: 'a', occurred_on: '2026-11-11' },
      { id: 'b', occurred_on: '2026-11-11' },
      { id: 'c', occurred_on: '2026-11-10' },
    ]

    expect(groupByDay(rows)).toEqual([
      { date: '2026-11-11', transactions: [rows[0], rows[1]] },
      { date: '2026-11-10', transactions: [rows[2]] },
    ])
  })

  it('gives no days for an empty list', () => {
    expect(groupByDay([])).toEqual([])
  })
})
