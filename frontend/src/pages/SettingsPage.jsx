import { useAuth } from '../auth/authContext.js'
import PageHeader from '../components/PageHeader.jsx'

// Read-only for now. Editing the display name needs a profile endpoint, which
// depends on how authentication is implemented.
export default function SettingsPage() {
  const { user } = useAuth()

  return (
    <>
      <PageHeader title="Settings" description="Your profile. Editing arrives with the profile API." />
      <section className="panel">
        <h2>Profile</h2>
        <dl className="profile-list">
          <div>
            <dt>Display name</dt>
            <dd>{user.display_name ?? '—'}</dd>
          </div>
          <div>
            <dt>Email</dt>
            <dd>{user.email}</dd>
          </div>
          <div>
            <dt>User ID</dt>
            <dd>
              <code>{user.id}</code>
            </dd>
          </div>
        </dl>
      </section>
    </>
  )
}
