import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import {
  keysStillCurrent,
  notifyNewAlerts,
  readDismissed,
  visibleAlerts,
  writeDismissed,
} from '../alerts.js'
import { api, setRequestLogger } from '../api.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import AlertsDialog from '../components/AlertsDialog.jsx'
import Dialog from '../components/Dialog.jsx'
import {
  IconBell,
  IconBudgets,
  IconChart,
  IconDashboard,
  IconGoals,
  IconMoon,
  IconMore,
  IconPlus,
  IconReceipt,
  IconSettings,
  IconSignOut,
  IconSun,
  IconTransactions,
} from '../components/Icons.jsx'
import RequestLog from '../components/RequestLog.jsx'
import StatusPanel from '../components/StatusPanel.jsx'
import TransactionForm from '../components/TransactionForm.jsx'
import { DataContext } from '../data.js'
import { todayIso } from '../format.js'
import { initials } from '../people.js'
import { useTheme } from '../themeContext.js'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: IconDashboard },
  { to: '/transactions', label: 'Transactions', icon: IconTransactions },
  { to: '/budgets', label: 'Budgets', icon: IconBudgets },
  { to: '/bills', label: 'Bills', icon: IconReceipt },
  { to: '/goals', label: 'Saving goals', icon: IconGoals },
  { to: '/reports', label: 'Reports', icon: IconChart },
  { to: '/settings', label: 'Settings', icon: IconSettings },
]

// On a phone the first three sit in the bottom bar, either side of the add
// button; the rest are behind "More".
const PHONE_BAR = NAV_ITEMS.slice(0, 3)
const PHONE_MORE = NAV_ITEMS.slice(3)

// The request log and server status are for the team, not for users, so they
// only exist in a development build (npm run dev).
const DEV = import.meta.env.DEV
const LOG_LIMIT = 12
const DEV_TOOLS_KEY = 'moneysmart.devTools'

// How often the alerts are checked again while the app stays open, so a bill
// that becomes due at midnight shows up without a reload.
const ALERT_RECHECK_MS = 5 * 60 * 1000

export default function AppLayout() {
  const { user, signOut } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const navigate = useNavigate()
  const location = useLocation()

  // See data.js: one number that goes up whenever data changes anywhere.
  const [version, setVersion] = useState(0)
  const changed = useCallback(() => setVersion((v) => v + 1), [])
  const data = useMemo(() => ({ version, changed }), [version, changed])

  const [adding, setAdding] = useState(false)
  const [goals, setGoals] = useState([])
  const [showAlerts, setShowAlerts] = useState(false)
  const [showMore, setShowMore] = useState(false)

  // --- Alerts (MS-102) -------------------------------------------------------
  const [alerts, setAlerts] = useState([])
  // Keyed by the signed-in account, so two people sharing a browser do not
  // overwrite each other's dismissals.
  const [dismissed, setDismissed] = useState(() => readDismissed(user.id))

  useEffect(() => {
    let cancelled = false

    async function check() {
      try {
        const current = await api.listAlerts(todayIso())
        if (cancelled) return
        setAlerts(current)
        // Forget dismissals whose alert has gone, so the list cannot grow
        // forever and a returning alert is shown again.
        setDismissed((keys) => {
          const kept = keysStillCurrent(keys, current)
          writeDismissed(user.id, kept)
          return kept
        })
        notifyNewAlerts(current, user.id)
      } catch {
        // The bell is extra. If alerts cannot be loaded the pages themselves
        // still say what went wrong; the bell just shows nothing new.
      }
    }

    check()
    const timer = setInterval(check, ALERT_RECHECK_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [version, user.id])

  const openAlerts = visibleAlerts(alerts, dismissed)

  function dismissAlert(key) {
    setDismissed((keys) => {
      const next = [...keys, key]
      writeDismissed(user.id, next)
      return next
    })
  }

  // --- Quick add -------------------------------------------------------------
  // The one thing done most often, reachable from every page in one press.
  async function openAdd() {
    setAdding(true)
    try {
      setGoals(await api.listGoals())
    } catch {
      // The form still works without the goal list; only "Saving" loses its
      // goal picker.
    }
  }

  async function addTransaction(values) {
    await api.createTransaction(values)
    changed()
  }

  // --- Developer tools (development builds only) -----------------------------
  const [log, setLog] = useState([])
  const logId = useRef(0)
  const [showDevTools, setShowDevTools] = useState(
    () => DEV && localStorage.getItem(DEV_TOOLS_KEY) === 'on',
  )

  useEffect(() => {
    if (!DEV) return undefined
    setRequestLogger((entry) =>
      setLog((prev) =>
        [{ ...entry, id: ++logId.current }, ...prev].slice(0, LOG_LIMIT),
      ),
    )
    return () => setRequestLogger(null)
  }, [])

  function toggleDevTools() {
    const next = !showDevTools
    localStorage.setItem(DEV_TOOLS_KEY, next ? 'on' : 'off')
    setShowDevTools(next)
  }

  function handleSignOut() {
    signOut()
    navigate('/login', { replace: true })
  }

  const userName = nameOf(user)
  const moreIsCurrent = PHONE_MORE.some((item) => location.pathname.startsWith(item.to))

  const bell = (
    <button
      type="button"
      className="ghost icon-button bell-button"
      onClick={() => setShowAlerts(true)}
      aria-label={
        openAlerts.length === 0
          ? 'Alerts: nothing needs attention'
          : `Alerts: ${openAlerts.length} need attention`
      }
    >
      <IconBell size={18} />
      {openAlerts.length > 0 && <span className="bell-count">{openAlerts.length}</span>}
    </button>
  )

  return (
    <DataContext.Provider value={data}>
      <div className="shell">
        {/* Phone: top bar */}
        <header className="mobile-header">
          <Link to="/dashboard" className="sidebar-brand" style={{ padding: 0 }}>
            <div className="brand-monogram">M</div>
            <span className="brand-title">MoneySmart</span>
          </Link>
          <div className="mobile-header-actions">
            {bell}
            <Link to="/settings" className="avatar-circle" aria-label="Settings">
              {initials(userName)}
            </Link>
          </div>
        </header>

        {/* Desktop: sidebar */}
        <aside className="sidebar">
          <div className="sidebar-top">
            <Link to="/dashboard" className="sidebar-brand">
              <div className="brand-monogram">M</div>
              <span className="brand-title">MoneySmart</span>
            </Link>
            {bell}
          </div>

          <button type="button" className="sidebar-add" onClick={openAdd}>
            <IconPlus size={16} /> Add transaction
          </button>

          <nav aria-label="Main navigation" className="sidebar-nav">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon
              return (
                <NavLink key={item.to} to={item.to} className="nav-link">
                  <Icon size={18} />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
          </nav>

          <div className="sidebar-footer">
            <button
              type="button"
              className="theme-toggle"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
            >
              {theme === 'dark' ? <IconSun size={15} /> : <IconMoon size={15} />}
              <span>{theme === 'dark' ? 'Light mode' : 'Dark mode'}</span>
            </button>

            {DEV && (
              <button type="button" className="dev-tools-toggle" onClick={toggleDevTools}>
                {showDevTools ? 'Hide developer tools' : 'Show developer tools'}
              </button>
            )}

            <div className="sidebar-user">
              <div className="avatar-circle">{initials(userName)}</div>
              <div className="user-info">
                <span className="user-name">{userName}</span>
                <span className="user-role">{user.email}</span>
              </div>
              <button
                type="button"
                className="sidebar-signout-btn"
                onClick={handleSignOut}
                aria-label="Sign out"
                title="Sign out"
              >
                <IconSignOut size={16} />
              </button>
            </div>
          </div>
        </aside>

        <main className={`shell-main layout${showDevTools ? '' : ' layout-single'}`}>
          <div className="main-col">
            <Outlet context={{ openAdd }} />
          </div>

          {showDevTools && (
            <aside className="side-col" aria-label="Developer tools">
              <StatusPanel />
              <RequestLog entries={log} onClear={() => setLog([])} />
            </aside>
          )}
        </main>

        {/* Phone: bottom bar. Thumb-reachable, and the add button is in the
            middle because adding a transaction is what the app is opened for. */}
        <nav className="bottom-bar" aria-label="Main navigation">
          {PHONE_BAR.slice(0, 2).map((item) => (
            <BarLink key={item.to} item={item} />
          ))}
          <button type="button" className="bottom-add" onClick={openAdd} aria-label="Add transaction">
            <IconPlus size={22} />
          </button>
          <BarLink item={PHONE_BAR[2]} />
          <button
            type="button"
            className={`bottom-link${moreIsCurrent ? ' active' : ''}`}
            onClick={() => setShowMore(true)}
          >
            <IconMore size={20} />
            <span>More</span>
          </button>
        </nav>
      </div>

      {adding && (
        <Dialog title="Add transaction" onClose={() => setAdding(false)}>
          <TransactionForm
            goals={goals}
            submitLabel="Add transaction"
            onSubmit={addTransaction}
            onCancel={() => setAdding(false)}
          />
        </Dialog>
      )}

      {showAlerts && (
        <AlertsDialog
          alerts={openAlerts}
          onDismiss={dismissAlert}
          onClose={() => setShowAlerts(false)}
        />
      )}

      {showMore && (
        <Dialog title="More" onClose={() => setShowMore(false)}>
          <div className="more-list">
            {PHONE_MORE.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className="nav-link"
                  onClick={() => setShowMore(false)}
                >
                  <Icon size={18} />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
            <button type="button" className="nav-link" onClick={toggleTheme}>
              {theme === 'dark' ? <IconSun size={18} /> : <IconMoon size={18} />}
              <span>{theme === 'dark' ? 'Light mode' : 'Dark mode'}</span>
            </button>
            <button type="button" className="nav-link" onClick={handleSignOut}>
              <IconSignOut size={18} />
              <span>Sign out</span>
            </button>
          </div>
        </Dialog>
      )}
    </DataContext.Provider>
  )
}

function BarLink({ item }) {
  const Icon = item.icon
  return (
    <NavLink to={item.to} className="bottom-link">
      <Icon size={20} />
      <span>{item.label === 'Dashboard' ? 'Home' : item.label}</span>
    </NavLink>
  )
}
