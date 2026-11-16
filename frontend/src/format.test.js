import { describe, expect, it } from 'vitest'
import { dateRanges, monthRange, percentOf, shiftMonth, shortMonth } from './format.js'

describe('months', () => {
  it('moves a month key backwards and forwards across a year end', () => {
    expect(shiftMonth('2026-11', -1)).toBe('2026-10')
    expect(shiftMonth('2026-12', 1)).toBe('2027-01')
    expect(shiftMonth('2026-01', -1)).toBe('2025-12')
    expect(shiftMonth('2026-11', -5)).toBe('2026-06')
  })

  it('knows the first and last day of a month, leap years included', () => {
    expect(monthRange('2026-11')).toEqual({ start: '2026-11-01', end: '2026-11-30' })
    expect(monthRange('2028-02')).toEqual({ start: '2028-02-01', end: '2028-02-29' })
  })

  it('names a month for a chart axis', () => {
    expect(shortMonth('2026-11-01')).toMatch(/Nov/)
  })
})

describe('dateRanges', () => {
  // The 16th of November 2026, at noon so no timezone can move the day.
  const ranges = Object.fromEntries(
    dateRanges(new Date(2026, 10, 16, 12)).map((r) => [r.key, [r.start, r.end]]),
  )

  it('covers whole calendar months', () => {
    expect(ranges['this-month']).toEqual(['2026-11-01', '2026-11-30'])
    expect(ranges['last-month']).toEqual(['2026-10-01', '2026-10-31'])
    expect(ranges['last-3-months']).toEqual(['2026-09-01', '2026-11-30'])
    expect(ranges['this-year']).toEqual(['2026-01-01', '2026-12-31'])
  })

  it('counts today as one of the last 30 days', () => {
    expect(ranges['last-30']).toEqual(['2026-10-18', '2026-11-16'])
  })

  it('reaches back across a year end in January', () => {
    const january = dateRanges(new Date(2027, 0, 5, 12))

    expect(january.find((r) => r.key === 'last-month').start).toBe('2026-12-01')
  })
})

describe('percentOf', () => {
  it('rounds to a whole percent and never divides by zero', () => {
    expect(percentOf(1, 3)).toBe(33)
    expect(percentOf(5, 0)).toBe(0)
  })
})
