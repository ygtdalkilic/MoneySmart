import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { api } from '../api.js'
import { useAuth } from '../auth/authContext.js'
import { ErrorNote } from '../components/AsyncState.jsx'

// Mirrors the backend rules so most mistakes are caught before a request.
const MIN_PASSWORD = 8
const MAX_PASSWORD_BYTES = 72

function passwordProblem(password, confirm) {
  if (password.length < MIN_PASSWORD) {
    return `Password must be at least ${MIN_PASSWORD} characters`
  }
  if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES) {
    return 'Password is too long'
  }
  if (password !== confirm) return 'Passwords do not match'
  return null
}

export default function SignupPage() {
  const { user, signIn } = useAuth()
  const navigate = useNavigate()
  const [values, setValues] = useState({
    display_name: '',
    email: '',
    password: '',
    confirm: '',
  })
  const [error, setError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    document.title = 'Create account · MoneySmart'
  }, [])

  if (user) return <Navigate to="/dashboard" replace />

  function update(field) {
    return (e) => setValues((v) => ({ ...v, [field]: e.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const problem = passwordProblem(values.password, values.confirm)
    if (problem) {
      setError(problem)
      return
    }
    setError(null)
    setSubmitting(true)
    try {
      signIn(
        await api.register({
          email: values.email,
          password: values.password,
          display_name: values.display_name || null,
        }),
      )
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(err.message)
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <div style={{ textAlign: 'center', marginBottom: '8px' }}>
          <div className="brand-monogram" style={{ margin: '0 auto 12px', width: '44px', height: '44px', fontSize: '18px' }}>
            M
          </div>
          <h1>Create your account</h1>
          <p className="muted small" style={{ marginTop: '4px' }}>
            Get started with MoneySmart today.
          </p>
        </div>

        <label>
          <span>
            Name <span className="muted font-mono" style={{ fontSize: '11px' }}>(optional)</span>
          </span>
          <input
            autoComplete="name"
            value={values.display_name}
            onChange={update('display_name')}
            maxLength={100}
            autoFocus
          />
        </label>

        <label>
          Email
          <input
            type="email"
            autoComplete="email"
            value={values.email}
            onChange={update('email')}
            required
          />
        </label>

        <label>
          Password
          <input
            type="password"
            autoComplete="new-password"
            value={values.password}
            onChange={update('password')}
            aria-describedby="password-hint"
            required
          />
        </label>
        <p id="password-hint" className="muted small" style={{ fontSize: '11.5px', marginTop: '-8px' }}>
          At least {MIN_PASSWORD} characters.
        </p>

        <label>
          Confirm password
          <input
            type="password"
            autoComplete="new-password"
            value={values.confirm}
            onChange={update('confirm')}
            required
          />
        </label>

        {error && (
          <ErrorNote message={error} />
        )}

        <button type="submit" disabled={submitting} style={{ marginTop: '6px', padding: '10px' }}>
          {submitting ? 'Creating account…' : 'Create account'}
        </button>

        <p className="small muted" style={{ textAlign: 'center' }}>
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
        <p className="small muted" style={{ textAlign: 'center' }}>
          By creating an account you agree to how MoneySmart{' '}
          <Link to="/privacy">stores your data</Link>.
        </p>
      </form>
    </main>
  )
}
