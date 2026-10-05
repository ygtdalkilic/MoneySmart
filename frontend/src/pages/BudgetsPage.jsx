import { useAuth } from '../auth/authContext.js'
import BudgetsSection from '../components/BudgetsSection.jsx'
import PageHeader from '../components/PageHeader.jsx'

export default function BudgetsPage() {
  const { user } = useAuth()

  return (
    <>
      <PageHeader title="Budgets" description="Spending limits per category and period." />
      <BudgetsSection key={user.id} validUser />
    </>
  )
}
