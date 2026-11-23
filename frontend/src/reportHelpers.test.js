import { describe, expect, it } from 'vitest'
import { groupingFor, toCsv } from './reportHelpers.js'

describe('groupingFor', () => {
  it('uses days for a month, weeks for a quarter, months beyond', () => {
    expect(groupingFor('2026-11-01', '2026-11-30')).toBe('day')
    expect(groupingFor('2026-09-01', '2026-11-30')).toBe('week')
    expect(groupingFor('2026-01-01', '2026-12-31')).toBe('month')
  })

  it('treats a single day as a day', () => {
    expect(groupingFor('2026-11-16', '2026-11-16')).toBe('day')
  })

  it('does not break on dates the wrong way round', () => {
    expect(groupingFor('2026-11-30', '2026-11-01')).toBe('month')
  })
})

describe('toCsv', () => {
  it('quotes cells that would otherwise split or break the row', () => {
    expect(
      toCsv([
        ['Category', 'Spending'],
        ['Food, drink', '10.00'],
        ['Say "hi"', '2.00'],
      ]),
    ).toBe('Category,Spending\n"Food, drink",10.00\n"Say ""hi""",2.00')
  })
})
