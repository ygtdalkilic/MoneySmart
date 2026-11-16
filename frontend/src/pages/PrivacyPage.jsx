import { useEffect } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../auth/authContext.js'

// What the app keeps about a person, in plain words (MS-134). A page anyone
// can open, signed in or not, because it is linked from the sign-up form.
//
// Every statement here is something the code actually does. If the code
// changes (a new table, a new service), this page changes with it.
export default function PrivacyPage() {
  const { user } = useAuth()

  useEffect(() => {
    document.title = 'Your data · MoneySmart'
  }, [])

  return (
    <main className="auth-page">
      <article className="panel prose">
        <p className="mono-tag">MoneySmart</p>
        <h1>Your data</h1>
        <p className="muted">
          MoneySmart is a final-year student project (PRJ666, Group 2). This page says
          plainly what it stores and what you can do about it. It is not legal advice.
        </p>

        <h2>What is stored</h2>
        <ul>
          <li>
            <strong>Your account:</strong> your email, your display name if you gave one,
            and your password in scrambled form (a bcrypt hash). The password itself is
            never stored and nobody on the team can read it.
          </li>
          <li>
            <strong>What you enter:</strong> your transactions, budgets, bills and saving
            goals, including any notes you type.
          </li>
          <li>
            <strong>Files you import:</strong> only the rows are saved as transactions. The
            file itself is not kept.
          </li>
        </ul>

        <h2>What is not stored or done</h2>
        <ul>
          <li>No connection to your bank. MoneySmart never sees a bank login or a card number.</li>
          <li>No advertising, no tracking of what you click, and nothing is sold or shared.</li>
          <li>No one else using the app can see your data. Every request is checked against your own account.</li>
        </ul>

        <h2>On this device</h2>
        <p>
          Your browser remembers that you are signed in (for up to an hour after you last
          used the app), your light or dark theme, and which alerts you dismissed. Signing
          out removes the sign-in. Nothing else is kept on the device.
        </p>

        <h2>Where it lives</h2>
        <p>
          The data is in a PostgreSQL database hosted by Neon. The online version of the
          app runs on Render. Both are reached over an encrypted connection (HTTPS).
        </p>

        <h2>Taking it with you, or removing it</h2>
        <ul>
          <li>
            <strong>Export:</strong> the Transactions page downloads all of your
            transactions as a CSV file that any spreadsheet can open.
          </li>
          <li>
            <strong>Delete:</strong> Settings has &ldquo;Delete my account&rdquo;. It removes
            your account and every transaction, budget, bill and goal with it,
            immediately. It cannot be undone.
          </li>
        </ul>

        <p>
          <Link to={user ? '/settings' : '/login'}>
            {user ? 'Back to Settings' : 'Back to sign in'}
          </Link>
        </p>
      </article>
    </main>
  )
}
