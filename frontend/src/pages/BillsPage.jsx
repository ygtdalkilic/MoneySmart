import { useAuth } from '../auth/authContext.js'
import BillsSection from '../components/BillsSection.jsx'
import PageHeader from '../components/PageHeader.jsx'

export default function BillsPage() {
  const { user } = useAuth()

  return (
    <>
      <PageHeader
        title="Bills"
        description="Recurring payments: what is overdue, what is due soon, and what comes next."
      />
      <BillsSection key={user.id} validUser />
    </>
  )
}
