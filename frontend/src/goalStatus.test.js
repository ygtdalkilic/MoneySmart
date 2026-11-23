import { describe, expect, it } from 'vitest'
import { goalStatusLabel, inDisplayOrder, monthlyPlan } from './goalStatus.js'

describe('goal status', () => {
  it('is written for people', () => {
    expect(goalStatusLabel('ACTIVE')).toBe('Active')
    expect(goalStatusLabel('SOMETHING_NEW')).toBe('SOMETHING_NEW')
  })

  it('lists active goals first, nearest date first, finished ones last', () => {
    const goals = [
      { name: 'Done', status: 'ACHIEVED', target_date: '2026-01-01' },
      { name: 'Far', status: 'ACTIVE', target_date: '2027-06-01' },
      { name: 'Resting', status: 'PAUSED', target_date: '2026-12-01' },
      { name: 'Near', status: 'ACTIVE', target_date: '2026-12-15' },
    ]

    expect(inDisplayOrder(goals).map((g) => g.name)).toEqual(['Near', 'Far', 'Resting', 'Done'])
  })
})

describe('monthlyPlan', () => {
  it('spreads what is left over the months left', () => {
    expect(monthlyPlan(900, 90)).toEqual({ months: 3, perMonth: 300 })
  })

  it('counts a part month as a whole one, so the amount is never too low', () => {
    expect(monthlyPlan(100, 10)).toEqual({ months: 1, perMonth: 100 })
    expect(monthlyPlan(100, 31)).toEqual({ months: 2, perMonth: 50 })
  })

  it('has no plan once the goal is reached or the date has passed', () => {
    expect(monthlyPlan(0, 90)).toBeNull()
    expect(monthlyPlan(500, 0)).toBeNull()
    expect(monthlyPlan(500, -3)).toBeNull()
  })
})
