import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { api } from '../api.js'
import { useAuth } from '../auth/authContext.js'
import { ErrorNote } from '../components/AsyncState.jsx'

const SHOW_DEMO_ACCOUNTS = import.meta.env.DEV || import.meta.env.VITE_DEMO === '1'

export default function LoginPage() {
  const { user, sessionExpired, signIn } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    document.title = 'Sign in · MoneySmart'
  }, [])

  const from = location.state?.from
  const destination = from ? `${from.pathname}${from.search}` : '/dashboard'

  if (user) return <Navigate to={destination} replace />

  async function handleSubmit(event) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      signIn(await api.login({ email, password }))
      navigate(destination, { replace: true })
    } catch (err) {
      setError(err.message)
      setSubmitting(false)
    }
  }

  function fillDemo(demoEmail) {
    setEmail(demoEmail)
    setPassword('Password123!')
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <div style={{ textAlign: 'center', marginBottom: '8px' }}>
          <div className="brand-monogram" style={{ margin: '0 auto 12px', width: '44px', height: '44px', fontSize: '18px' }}>
            M
          </div>
          <h1>Sign in to MoneySmart</h1>
          <p className="muted small" style={{ marginTop: '4px' }}>
            Personal finance, made clear.
          </p>
        </div>

        <label>
          Email
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoFocus
          />
        </label>

        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>

        {/* Says why they are back here, when they did not click Sign out. */}
        {sessionExpired && !error && (
          <p className="notice" role="status">
            Your session ended. Please sign in again.
          </p>
        )}

        {error && <ErrorNote message={error} />}

        <button type="submit" disabled={submitting} style={{ marginTop: '4px', padding: '10px' }}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>

        <p className="small muted" style={{ textAlign: 'center' }}>
          No account? <Link to="/signup">Create one</Link>
        </p>
        <p className="small muted" style={{ textAlign: 'center' }}>
          <Link to="/privacy">What MoneySmart stores about you</Link>
        </p>

        {/* The demo accounts are for the team and the presentation, so they
            only appear in a development build (npm run dev) or a build made
            with VITE_DEMO=1. A normal build shows a plain sign-in form. */}
        {SHOW_DEMO_ACCOUNTS && (
        <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '14px', marginTop: '4px' }}>
          <p className="mono-tag" style={{ textAlign: 'center', marginBottom: '8px' }}>
            Quick fill demo accounts
          </p>
          <div style={{ display: 'flex', gap: '8px', justifyContent: 'center' }}>
            <button
              type="button"
              className="ghost small"
              onClick={() => fillDemo('alex.demo@example.com')}
              style={{ fontSize: '11px', padding: '4px 8px' }}
            >
              Alex (Demo)
            </button>
            <button
              type="button"
              className="ghost small"
              onClick={() => fillDemo('priya.demo@example.com')}
              style={{ fontSize: '11px', padding: '4px 8px' }}
            >
              Priya (Demo)
            </button>
          </div>
        </div>
        )}
      </form>
    </main>
  )
}
