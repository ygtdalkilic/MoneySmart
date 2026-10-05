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

// Frame shared by every signed-in page. The matched page renders in <Outlet />,
// so the sidebar and the API log stay mounted while the user moves between pages.
export default function AppLayout() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [log, setLog] = useState([])
  const logId = useRef(0)

  useEffect(() => {
    setRequestLogger((entry) =>
      setLog((prev) =>
        [{ ...entry, id: ++logId.current }, ...prev].slice(0, LOG_LIMIT),
      ),
    )
    return () => setRequestLogger(null)
  }, [])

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
      </aside>

      <main className="shell-main layout">
        <div className="main-col">
          <Outlet />
        </div>

        <aside className="side-col" aria-label="Developer tools">
          <StatusPanel />
          <RequestLog entries={log} onClear={() => setLog([])} />
        </aside>
      </main>
    </div>
  )
}
