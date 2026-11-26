import { describe, expect, it } from 'vitest'
import {
  billsToShow,
  byMostUsed,
  dueThisMonth,
  insights,
  ringBackground,
  ringSlices,
  savingsRate,
  suggestions,
} from './dashboardMetrics.js'

describe('savingsRate', () => {
  it('goes up when more is saved', () => {
    expect(savingsRate(1000, 100)).toBe(10)
    expect(savingsRate(1000, 900)).toBe(90)
  })

  it('is 0 with no income instead of dividing by zero', () => {
    expect(savingsRate(0, 500)).toBe(0)
  })
})

describe('byMostUsed', () => {
  it('puts the over-limit budget first and leaves the input alone', () => {
    const budgets = [
      { category: 'Dining', spent_percent: 85 },
      { category: 'Entertainment', spent_percent: 0 },
      { category: 'Transport', spent_percent: 110 },
    ]

    expect(byMostUsed(budgets).map((b) => b.category)).toEqual([
      'Transport',
      'Dining',
      'Entertainment',
    ])
    expect(budgets[0].category).toBe('Dining')
  })
})

describe('the budget ring', () => {
  const budgets = [
    { category: 'Dining', amount: 100, spent_amount: 50 },
    // Over its limit: fills its own quarter of the ring and no more.
    { category: 'Transport', amount: 100, spent_amount: 400 },
    { category: 'Groceries', amount: 200, spent_amount: 0 },
  ]

  it('gives each budget its share of the total limit', () => {
    expect(ringSlices(budgets).map((s) => s.share)).toEqual([0.125, 0.25, 0])
  })

  it('has no slices when nothing is budgeted', () => {
    expect(ringSlices([])).toEqual([])
    expect(ringBackground([])).toBe('conic-gradient(var(--track) 0deg 360deg)')
  })

  it('fills the rest of the ring with the empty colour', () => {
    const css = ringBackground([{ color: 'red', share: 0.25 }])

    expect(css).toBe('conic-gradient(red 0deg 90deg, var(--track) 90deg 360deg)')
  })
})

describe('bills on the dashboard', () => {
  const bills = [
    { name: 'Gym', status: 'UPCOMING', days_until_due: 20, type: 'EXPENSE', amount: 40, next_due_on: '2026-12-06' },
    { name: 'Netflix', status: 'OVERDUE', days_until_due: -2, type: 'EXPENSE', amount: 16.99, next_due_on: '2026-11-14' },
    { name: 'Old', status: 'PAUSED', days_until_due: -40, type: 'EXPENSE', amount: 99, next_due_on: '2026-10-01' },
    { name: 'Phone', status: 'DUE_SOON', days_until_due: 1, type: 'EXPENSE', amount: 50, next_due_on: '2026-11-17' },
    { name: 'Salary', status: 'DUE_SOON', days_until_due: 2, type: 'INCOME', amount: 2000, next_due_on: '2026-11-18' },
  ]

  it('shows overdue first, then due soon, and never a paused bill', () => {
    expect(billsToShow(bills).map((b) => b.name)).toEqual(['Netflix', 'Phone', 'Salary', 'Gym'])
    expect(billsToShow(bills, 2).map((b) => b.name)).toEqual(['Netflix', 'Phone'])
  })

  it('adds up what is still to pay this month, without income or paused bills', () => {
    expect(dueThisMonth(bills, '2026-11-30')).toBeCloseTo(66.99)
  })
})

describe('insights', () => {
  const totals = { income: 3200, spending: 1830, saved: 400 }
  const categories = [
    { category: 'Rent', spending: 1200 },
    { category: 'Groceries', spending: 200 },
  ]

  it('states facts with their numbers, at most three', () => {
    const lines = insights({
      totals,
      categories,
      budgets: [
        { category: 'Transport', amount: 150, remaining_amount: -15, spent_percent: 110, alert_status: 'EXCEEDED' },
      ],
      estimate: {
        categories: [{ category: 'Dining', jump: { from: '98.00', to: '237.00' } }],
      },
    })

    expect(lines).toHaveLength(3)
    expect(lines[0]).toContain('Transport is $15.00 over its $150.00 budget')
    expect(lines[1]).toContain('Dining went from $98.00 to $237.00')
    expect(lines[2]).toContain('Rent is the largest expense: $1,200.00, 66% of spending')
  })

  it('never tells the user what to do', () => {
    const lines = insights({ totals, categories, budgets: [], estimate: null })

    for (const line of lines) {
      expect(line).not.toMatch(/should|try|consider|review|reduce|cut back|need to/i)
    }
  })

  it('says nothing for an account with no data', () => {
    expect(insights({ totals: { income: 0, spending: 0, saved: 0 } })).toEqual([])
  })
})

describe('suggestions', () => {
  // 20 November: 20 days gone, 10 left in a 30-day month.
  const today = '2026-11-20'
  const budgets = [
    // $160 in 20 days is on pace for $240: passes its $200 limit.
    { category: 'Dining', amount: '200.00', spent_amount: '160.00', alert_status: 'WARNING' },
    // $100 in 20 days is on pace for $150: stays under $400.
    { category: 'Groceries', amount: '400.00', spent_amount: '100.00', alert_status: 'OK' },
    // Already over: the facts list says so, no idea repeats it.
    { category: 'Transport', amount: '100.00', spent_amount: '130.00', alert_status: 'EXCEEDED' },
  ]
  // $1,200 left over 6 months (Nov 2026 to May 2027) is $200 a month.
  const goals = [
    { name: 'Vacation', status: 'ACTIVE', target_amount: '2000.00', saved_amount: '800.00', target_date: '2027-05-01' },
    { name: 'Done one', status: 'COMPLETED', target_amount: '50.00', saved_amount: '50.00', target_date: '2026-12-01' },
  ]
  const estimate = {
    categories: [{ category: 'Dining', jump: { from: '98.00', to: '237.00' } }],
  }

  it('gives the budget on pace to pass first, then what a jump would free for the goal', () => {
    const lines = suggestions({ today, budgets, goals, estimate })

    expect(lines).toHaveLength(2)
    expect(lines[0]).toBe(
      'At this pace Dining passes its $200.00 budget before the month ends. Keeping to $4.00 a day for the last 10 days would stay within it.',
    )
    expect(lines[1]).toBe(
      'Bringing Dining back to $98.00 a month would free $139.00 a month, 70% of what Vacation needs each month.',
    )
  })

  it('works out the monthly amount that reaches the goal on time', () => {
    const lines = suggestions({ today, budgets: [], goals, estimate: null })

    expect(lines).toHaveLength(1)
    expect(lines[0]).toContain('Saving $200.00 a month would reach Vacation ($2,000.00) by')
  })

  it('says when going back would cover the goal completely', () => {
    const small = [{ ...goals[0], saved_amount: '1900.00' }]
    const lines = suggestions({ today, goals: small, estimate })

    expect(lines[0]).toContain('$139.00 a month, more than Vacation needs each month.')
  })

  it('does not judge the pace in the first days of the month', () => {
    const lines = suggestions({ today: '2026-11-03', budgets, goals: [], estimate: null })

    expect(lines).toEqual([])
  })

  it('says nothing for an account with no data', () => {
    expect(suggestions({ today })).toEqual([])
  })
})
