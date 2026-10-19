import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { setRequestLogger } from '../api.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import RequestLog from '../components/RequestLog.jsx'
import StatusPanel from '../components/StatusPanel.jsx'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/transactions', label: 'Transactions' },
  { to: '/budgets', label: 'Budgets' },
  { to: '/goals', label: 'Saving goals' },
  { to: '/settings', label: 'Settings' },
]

const LOG_LIMIT = 12
const DEV_TOOLS_KEY = 'moneysmart.devTools'

// Frame shared by every signed-in page. The matched page renders in <Outlet />,
// so the sidebar and the API log stay mounted while the user moves between pages.
export default function AppLayout() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [log, setLog] = useState([])
  const logId = useRef(0)
  // Off by default: a normal user has no use for the request log. The choice
  // is remembered in the browser, so it survives a refresh.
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

  function toggleDevTools() {
    const next = !showDevTools
    localStorage.setItem(DEV_TOOLS_KEY, next ? 'on' : 'off')
    setShowDevTools(next)
  }

  function handleSignOut() {
    signOut()
    navigate('/login', { replace: true })
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <p className="brand">MoneySmart</p>

        <nav aria-label="Main">
          <ul className="nav-list">
            {NAV_ITEMS.map((item) => (
              <li key={item.to}>
                <NavLink to={item.to} className="nav-link">
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar-user">
          <span className="muted small">Signed in as</span>
          <strong>{nameOf(user)}</strong>
          <button type="button" className="ghost" onClick={handleSignOut}>
            Sign out
          </button>
        </div>

        <button type="button" className="ghost small" onClick={toggleDevTools}>
          {showDevTools ? 'Hide developer tools' : 'Show developer tools'}
        </button>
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
