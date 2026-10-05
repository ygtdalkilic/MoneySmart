import { Link } from 'react-router'
import { nameOf, useAuth } from '../auth/authContext.js'
import PageHeader from '../components/PageHeader.jsx'

const SHORTCUTS = [
  {
    to: '/transactions',
    title: 'Transactions',
    text: 'Record income and expenses, then filter by type, category and date.',
  },
  {
    to: '/budgets',
    title: 'Budgets',
    text: 'Set monthly limits per category and see what is spent and left.',
  },
  {
    to: '/goals',
    title: 'Saving goals',
    text: 'Track progress toward a target amount and date.',
  },
]

// Placeholder until the real dashboard (month totals, budget cards, goal
// snapshot, recent transactions, alerts) is built in milestone 5.
export default function DashboardPage() {
  const { user } = useAuth()

  return (
    <>
      <PageHeader
        title="Dashboard"
        description={`Welcome back, ${nameOf(user)}. The full dashboard is coming in the next milestone.`}
      />
      <ul className="shortcut-grid">
        {SHORTCUTS.map((s) => (
          <li key={s.to}>
            <Link to={s.to} className="panel shortcut">
              <h2>{s.title}</h2>
              <p className="muted small">{s.text}</p>
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}
