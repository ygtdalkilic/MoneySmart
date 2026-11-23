import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { notificationsOn, notificationsSupported, setNotifications } from '../alerts.js'
import { api } from '../api.js'
import { nameOf, useAuth } from '../auth/authContext.js'
import { ErrorNote } from '../components/AsyncState.jsx'
import Dialog from '../components/Dialog.jsx'
import PageHeader from '../components/PageHeader.jsx'
import { initials } from '../people.js'
import { useTheme } from '../themeContext.js'

const MIN_PASSWORD = 8

// MS-026: the display name. Email is the login identity and would need a
// confirmation step to change, so it is shown but not editable.
function DisplayNameForm() {
  const { user, updateUser } = useAuth()
  // An account that never set a name has null, which an input cannot hold.
  const [value, setValue] = useState(user.display_name ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)

  const trimmed = value.trim()
  const changed = trimmed !== (user.display_name ?? '')

  async function handleSubmit(event) {
    event.preventDefault()
    setError(null)
    setSaved(false)
    setSaving(true)
    try {
      // Empty means "clear it", which the backend expects as null.
      updateUser(await api.updateMe({ display_name: trimmed || null }))
      setSaved(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="settings-form" onSubmit={handleSubmit}>
      <label>
        Display name
        <input
          value={value}
          onChange={(e) => {
            setValue(e.target.value)
            setSaved(false)
          }}
          maxLength={100}
          placeholder={user.email}
          autoComplete="name"
        />
      </label>
      <p className="muted small">
        Shown in the menu and on the dashboard. Leave it empty to use your email address.
      </p>
      {error && <ErrorNote message={error} />}
      {saved && !error && (
        <p className="notice" role="status">
          Display name saved.
        </p>
      )}
      <div className="form-actions">
        <button type="submit" disabled={saving || !changed}>
          {saving ? 'Saving…' : 'Save name'}
        </button>
      </div>
    </form>
  )
}

// MS-092: change password. The current password is asked for, so someone who
// finds the app open on a shared computer cannot lock the owner out.
function PasswordForm() {
  const EMPTY = { current_password: '', new_password: '', again: '' }
  const [values, setValues] = useState(EMPTY)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)

  const set = (field) => (e) => {
    setValues((v) => ({ ...v, [field]: e.target.value }))
    setSaved(false)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError(null)
    setSaved(false)
    if (values.new_password !== values.again) {
      setError('The two new passwords do not match.')
      return
    }
    setSaving(true)
    try {
      await api.changePassword({
        current_password: values.current_password,
        new_password: values.new_password,
      })
      setValues(EMPTY)
      setSaved(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="settings-form" onSubmit={handleSubmit}>
      <label>
        Current password
        <input
          type="password"
          value={values.current_password}
          onChange={set('current_password')}
          autoComplete="current-password"
          required
        />
      </label>
      <label>
        New password
        <input
          type="password"
          value={values.new_password}
          onChange={set('new_password')}
          autoComplete="new-password"
          minLength={MIN_PASSWORD}
          required
        />
      </label>
      <label>
        New password again
        <input
          type="password"
          value={values.again}
          onChange={set('again')}
          autoComplete="new-password"
          minLength={MIN_PASSWORD}
          required
        />
      </label>
      <p className="muted small">
        At least {MIN_PASSWORD} characters, and not one of the passwords people try
        first (such as &ldquo;password123&rdquo;).
      </p>
      {error && <ErrorNote message={error} />}
      {saved && !error && (
        <p className="notice" role="status">
          Password changed. Use the new one next time you sign in.
        </p>
      )}
      <div className="form-actions">
        <button type="submit" disabled={saving}>
          {saving ? 'Saving…' : 'Change password'}
        </button>
      </div>
    </form>
  )
}

// MS-107: browser notifications for new alerts, off until switched on here.
function NotificationSetting() {
  const [on, setOn] = useState(notificationsOn)
  const [refused, setRefused] = useState(false)

  async function toggle() {
    const next = await setNotifications(!on)
    // Asked for on, still off: the browser (or the user, in its prompt)
    // said no. Say so, instead of a switch that silently does nothing.
    setRefused(!on && !next)
    setOn(next)
  }

  if (!notificationsSupported()) {
    return (
      <p className="muted small">
        This browser cannot show notifications. Alerts still appear under the bell.
      </p>
    )
  }

  return (
    <>
      <div className="setting-row">
        <div>
          <p className="setting-title">Notify me about new alerts</p>
          <p className="muted small">
            A bill that becomes due or a budget that goes over its limit pops up as a
            notification while MoneySmart is open. Nothing is sent when it is closed.
          </p>
        </div>
        <button type="button" className="ghost" onClick={toggle} aria-pressed={on}>
          {on ? 'On' : 'Off'}
        </button>
      </div>
      {refused && (
        <p className="error">
          The browser did not allow notifications. Allow them for this site in the
          browser&rsquo;s settings, then switch this on again.
        </p>
      )}
    </>
  )
}

// MS-093: delete the account and everything in it. Typing the password is
// the "are you sure": it cannot be done by a slip of the finger, or by
// someone who only has the open tab.
function DeleteAccount() {
  const { signOut } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState(null)

  async function handleSubmit(event) {
    event.preventDefault()
    setError(null)
    setDeleting(true)
    try {
      await api.deleteAccount(password)
      signOut()
      navigate('/login', { replace: true })
    } catch (err) {
      setError(err.message)
      setDeleting(false)
    }
  }

  return (
    <>
      <div className="setting-row">
        <div>
          <p className="setting-title">Delete my account</p>
          <p className="muted small">
            Removes your account and every transaction, budget, bill and goal in it.
            This cannot be undone. Export your transactions first if you want a copy.
          </p>
        </div>
        <button type="button" className="danger" onClick={() => setOpen(true)}>
          Delete account
        </button>
      </div>

      {open && (
        <Dialog title="Delete your account?" onClose={() => setOpen(false)}>
          <form className="settings-form" onSubmit={handleSubmit}>
            <p className="dialog-detail">
              Everything you have entered will be removed for good. Type your password
              to confirm.
            </p>
            <label>
              Password
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
                autoFocus
              />
            </label>
            {error && <ErrorNote message={error} />}
            <div className="form-actions">
              <button type="button" className="ghost" onClick={() => setOpen(false)}>
                Keep my account
              </button>
              <button type="submit" className="danger" disabled={deleting}>
                {deleting ? 'Deleting…' : 'Delete everything'}
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </>
  )
}

export default function SettingsPage() {
  const { user, signOut } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const navigate = useNavigate()
  const displayName = nameOf(user)

  return (
    <>
      <PageHeader title="Settings" description="Your account and how the app behaves." />

      <section className="panel">
        <div className="panel-head">
          <h2>Profile</h2>
        </div>
        <div className="profile-summary">
          <div className="avatar-circle avatar-large">{initials(displayName)}</div>
          <div>
            <h3>{displayName}</h3>
            <p className="muted small">{user.email}</p>
          </div>
        </div>
        <DisplayNameForm />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Password</h2>
        </div>
        <PasswordForm />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Preferences</h2>
        </div>
        <div className="setting-row">
          <div>
            <p className="setting-title">Theme</p>
            <p className="muted small">Currently {theme === 'dark' ? 'dark' : 'light'}.</p>
          </div>
          <button type="button" className="ghost" onClick={toggleTheme}>
            Switch to {theme === 'dark' ? 'light' : 'dark'}
          </button>
        </div>
        <NotificationSetting />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Your data</h2>
        </div>
        <div className="setting-row">
          <div>
            <p className="setting-title">What MoneySmart stores</p>
            <p className="muted small">
              What is kept, where, and what is never collected.
            </p>
          </div>
          <Link to="/privacy" className="button ghost">
            Read
          </Link>
        </div>
        <div className="setting-row">
          <div>
            <p className="setting-title">Export</p>
            <p className="muted small">
              Download your transactions as a CSV file from the Transactions page.
            </p>
          </div>
          <Link to="/transactions" className="button ghost">
            Open
          </Link>
        </div>
        <div className="setting-row">
          <div>
            <p className="setting-title">Sign out</p>
            <p className="muted small">On this device only.</p>
          </div>
          <button
            type="button"
            className="ghost"
            onClick={() => {
              signOut()
              navigate('/login', { replace: true })
            }}
          >
            Sign out
          </button>
        </div>
        <DeleteAccount />
      </section>
    </>
  )
}
