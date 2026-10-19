import { nameOf, useAuth } from '../auth/authContext.js'
import PageHeader from '../components/PageHeader.jsx'
import { useTheme } from '../themeContext.js'

function getInitials(name) {
  if (!name) return 'MS'
  const parts = name.trim().split(/\s+/)
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase()
  }
  return parts[0].slice(0, 2).toUpperCase()
}

export default function SettingsPage() {
  const { user } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const displayName = nameOf(user)
  const initials = getInitials(displayName)

  return (
    <>
      <PageHeader
        tag="Account & Preferences"
        title="Settings"
        description="Your personal profile and workspace configurations."
      />

      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Personal Profile</p>
            <h2>User Details</h2>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', padding: '10px 0' }}>
          <div className="avatar-circle" style={{ width: '56px', height: '56px', fontSize: '18px' }}>
            {initials}
          </div>
          <div>
            <h3 style={{ fontSize: '18px' }}>{displayName}</h3>
            <p className="muted small">{user.email}</p>
          </div>
        </div>

        <dl className="profile-list" style={{ marginTop: '8px' }}>
          <div>
            <dt>Display name</dt>
            <dd>{user.display_name ?? '—'}</dd>
          </div>
          <div>
            <dt>Email address</dt>
            <dd>{user.email}</dd>
          </div>
          <div>
            <dt>Account ID</dt>
            <dd>
              <code>{user.id}</code>
            </dd>
          </div>
        </dl>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div className="panel-title-group">
            <p className="mono-tag">Preferences</p>
            <h2>Workspace Defaults</h2>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '14px' }}>
          <div style={{ background: 'var(--surface-alt)', padding: '14px', borderRadius: '12px' }}>
            <span className="mono-tag">Currency</span>
            <p style={{ fontWeight: 600, marginTop: '4px', color: 'var(--text-h)' }}>CAD ($ - Canadian Dollar)</p>
          </div>
          <div style={{ background: 'var(--surface-alt)', padding: '14px', borderRadius: '12px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px' }}>
            <div>
              <span className="mono-tag">Theme</span>
              <p style={{ fontWeight: 600, marginTop: '4px', color: 'var(--text-h)' }}>
                {theme === 'dark' ? 'Kanso Sumi Night (Dark)' : 'Kanso Warm Porcelain (Light)'}
              </p>
            </div>
            <button type="button" className="ghost small" onClick={toggleTheme}>
              {theme === 'dark' ? 'Light' : 'Dark'}
            </button>
          </div>
          <div style={{ background: 'var(--surface-alt)', padding: '14px', borderRadius: '12px' }}>
            <span className="mono-tag">Budget Cycle</span>
            <p style={{ fontWeight: 600, marginTop: '4px', color: 'var(--text-h)' }}>Monthly (Calendar Month)</p>
          </div>
        </div>
      </section>
    </>
  )
}
