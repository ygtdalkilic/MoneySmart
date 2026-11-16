// Which alerts the user has dismissed, and which ones the browser has already
// shown as a notification. Both are remembered in this browser only
// (localStorage): the backend works alerts out fresh on every request and
// stores nothing (see backend/app/alerts.py).
//
// Each alert has a `key` that stays the same for the same situation, for
// example "bill-overdue:<bill id>:2026-11-14". Remembering keys is enough:
// when the bill is paid its alert disappears, and next month's reminder has a
// different key, so it shows up again by itself.

const DISMISSED_KEY = 'moneysmart.dismissedAlerts'
const NOTIFIED_KEY = 'moneysmart.notifiedAlerts'
const NOTIFY_PREF_KEY = 'moneysmart.notifications'

// Storage can throw (private browsing, blocked site data). Alerts then simply
// cannot be dismissed for longer than the page is open.
function readKeys(storageKey) {
  try {
    const keys = JSON.parse(localStorage.getItem(storageKey))
    return Array.isArray(keys) ? keys : []
  } catch {
    return []
  }
}

function writeKeys(storageKey, keys) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(keys))
  } catch {
    // see readKeys
  }
}

// The alerts still to show: everything the backend sent, minus the dismissed.
export function visibleAlerts(alerts, dismissed) {
  return alerts.filter((alert) => !dismissed.includes(alert.key))
}

// Remembered keys that no longer match any current alert are dropped, so the
// list cannot grow forever, and an alert that goes away and later comes back
// (a budget that dips under its limit and goes over again) is shown again.
export function keysStillCurrent(keys, alerts) {
  const current = new Set(alerts.map((alert) => alert.key))
  return keys.filter((key) => current.has(key))
}

// Alerts worth a notification: serious ones the browser has not shown yet.
// Low-severity alerts ("a goal is a little behind") stay in the list only.
export function alertsToNotify(alerts, notified, dismissed) {
  return alerts.filter(
    (alert) =>
      alert.severity !== 'low' &&
      !notified.includes(alert.key) &&
      !dismissed.includes(alert.key),
  )
}

export const readDismissed = () => readKeys(DISMISSED_KEY)
export const writeDismissed = (keys) => writeKeys(DISMISSED_KEY, keys)

// --- Browser notifications (MS-107) ------------------------------------------
// Off until the user switches them on in Settings. They only appear while
// the app is open in a tab or installed: nothing runs when it is closed.

export function notificationsSupported() {
  return typeof window !== 'undefined' && 'Notification' in window
}

export function notificationsOn() {
  try {
    return (
      notificationsSupported() &&
      Notification.permission === 'granted' &&
      localStorage.getItem(NOTIFY_PREF_KEY) === 'on'
    )
  } catch {
    return false
  }
}

// Turning on asks the browser for permission the first time. Returns whether
// notifications are on afterwards, so the switch can show the truth even
// when the user says no.
export async function setNotifications(on) {
  try {
    if (!on) {
      localStorage.setItem(NOTIFY_PREF_KEY, 'off')
      return false
    }
    if (!notificationsSupported()) return false
    const permission =
      Notification.permission === 'default'
        ? await Notification.requestPermission()
        : Notification.permission
    if (permission !== 'granted') return false
    localStorage.setItem(NOTIFY_PREF_KEY, 'on')
    return true
  } catch {
    return false
  }
}

// Shows a notification for each new serious alert, once. Called every time
// the alerts are loaded.
export function notifyNewAlerts(alerts) {
  const notified = keysStillCurrent(readKeys(NOTIFIED_KEY), alerts)

  if (notificationsOn()) {
    for (const alert of alertsToNotify(alerts, notified, readDismissed())) {
      try {
        new Notification(alert.title, { body: alert.detail, tag: alert.key })
      } catch {
        // Some phones only allow notifications from a service worker. The
        // alert is still in the bell, so nothing is lost.
      }
      notified.push(alert.key)
    }
  }

  writeKeys(NOTIFIED_KEY, notified)
}
