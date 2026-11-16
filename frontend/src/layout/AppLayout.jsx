import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { setRequestLogger } from '../api.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import {
  IconBell,
  IconBudgets,
  IconClose,
  IconDashboard,
  IconGoals,
  IconMenu,
  IconMoon,
  IconSettings,
  IconSun,
  IconTransactions,
  IconLayers,
} from '../components/Icons.jsx'
import RequestLog from '../components/RequestLog.jsx'
import StatusPanel from '../components/StatusPanel.jsx'
import { useTheme } from '../themeContext.js'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Overview', icon: IconDashboard },
  { to: '/transactions', label: 'Transactions', icon: IconTransactions },
  { to: '/budgets', label: 'Budgets', icon: IconBudgets },
  { to: '/bills', label: 'Bills', icon: IconBell },
  { to: '/goals', label: 'Saving goals', icon: IconGoals },
  { to: '/reports', label: 'Reports', icon: IconLayers },
  { to: '/settings', label: 'Settings', icon: IconSettings },
]

const LOG_LIMIT = 12
const DEV_TOOLS_KEY = 'moneysmart.devTools'

function getInitials(name) {
  if (!name) return 'MS'
  const parts = name.trim().split(/\s+/)
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase()
  }
  return parts[0].slice(0, 2).toUpperCase()
}

export default function AppLayout() {
  const { user, signOut } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const navigate = useNavigate()
  const [log, setLog] = useState([])
  const logId = useRef(0)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  // Off by default: a normal user has no use for the request log.
  const [showDevTools, setShowDevTools] = useState(
    () => localStorage.getItem(DEV_TOOLS_KEY) === 'on',
  )

  useEffect(() => {
    setRequestLogger((entry) =>
      setLog((prev) =>
        [{ ...entry, id: ++logId.current }, ...prev].slice(0, LOG_LIMIT),
      ),
    )
    return () => setRequestLogger(null)
  }, [])

  function closeMobileMenu() {
    setMobileMenuOpen(false)
  }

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
  const initials = getInitials(userName)

  return (
    <div className="shell">
      {/* Mobile Top Header */}
      <header className="mobile-header">
        <Link to="/dashboard" className="sidebar-brand" style={{ padding: 0 }}>
          <div className="brand-monogram">M</div>
          <span className="brand-title">MoneySmart</span>
        </Link>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <button
            type="button"
            className="ghost"
            style={{ padding: '6px' }}
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
            title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
          >
            {theme === 'dark' ? <IconSun size={18} /> : <IconMoon size={18} />}
          </button>
          <div className="avatar-circle">{initials}</div>
          
          <button
            type="button"
            className="ghost"
            style={{ padding: '6px' }}
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-navigation"
          >
            {mobileMenuOpen ? <IconClose size={20} /> : <IconMenu size={20} />}
          </button>
        </div>
      </header>

      {/* Mobile Drawer Menu */}
      <nav
        id="mobile-navigation"
        aria-label="Mobile navigation"
        className={`mobile-nav-drawer ${mobileMenuOpen ? 'open' : ''}`}
      >
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className="nav-link"
              onClick={closeMobileMenu}
            >
              <Icon size={18} />
              {item.label}
            </NavLink>
          )
        })}
        <div style={{ marginTop: '10px', paddingTop: '10px', borderTop: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span className="small muted">Signed in as <strong>{userName}</strong></span>
          <button type="button" className="ghost small" onClick={handleSignOut}>
            Sign out
          </button>
        </div>
      </nav>

      {/* Desktop Sidebar */}
      <aside className="sidebar">
        <Link to="/dashboard" className="sidebar-brand">
          <div className="brand-monogram">M</div>
          <span className="brand-title">MoneySmart</span>
        </Link>

        <span className="mono-tag" style={{ padding: '0 8px', marginTop: '12px' }}>
          Workspace
        </span>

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

          <button type="button" className="dev-tools-toggle" onClick={toggleDevTools}>
            {showDevTools ? 'Hide developer tools' : 'Show developer tools'}
          </button>

          <div className="sidebar-user">
            <div className="avatar-circle">{initials}</div>
            <div className="user-info">
              <span className="user-name">{userName}</span>
              <span className="user-role">Personal account</span>
            </div>
            <button
              type="button"
              className="sidebar-signout-btn"
              onClick={handleSignOut}
              title="Sign out"
            >
              Exit
            </button>
          </div>
        </div>
      </aside>

      <main className={`shell-main layout${showDevTools ? '' : ' layout-single'}`}>
        <div className="main-col">
          <Outlet />
        </div>

        {showDevTools && (
          <aside className="side-col" aria-label="Developer tools">
            <StatusPanel />
            <RequestLog entries={log} onClear={() => setLog([])} />
          </aside>
        )}
      </main>
    </div>
  )
}
