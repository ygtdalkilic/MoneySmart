import { describe, expect, it } from 'vitest'
import { alertsToNotify, keysStillCurrent, visibleAlerts } from './alerts.js'

const overdue = { key: 'bill-overdue:1:2026-11-14', severity: 'high' }
const near = { key: 'budget-near:2', severity: 'medium' }
const behind = { key: 'goal-behind:3', severity: 'low' }
const alerts = [overdue, near, behind]

describe('alerts in the bell', () => {
  it('hides the ones that were dismissed', () => {
    expect(visibleAlerts(alerts, [near.key])).toEqual([overdue, behind])
  })

  it('shows everything when nothing was dismissed', () => {
    expect(visibleAlerts(alerts, [])).toEqual(alerts)
  })
})

describe('remembered keys', () => {
  it('forgets a dismissal once its alert is gone, so a returning alert shows again', () => {
    const remembered = [near.key, 'bill-overdue:1:2026-10-14']

    expect(keysStillCurrent(remembered, alerts)).toEqual([near.key])
  })
})

describe('browser notifications', () => {
  it('announces serious alerts once, and never a dismissed or low one', () => {
    expect(alertsToNotify(alerts, [], [])).toEqual([overdue, near])
    expect(alertsToNotify(alerts, [overdue.key], [])).toEqual([near])
    expect(alertsToNotify(alerts, [], [near.key])).toEqual([overdue])
  })
})
