import { useAuth } from '../auth/authContext.js'
import PageHeader from '../components/PageHeader.jsx'
import TransactionsSection from '../components/TransactionsSection.jsx'

export default function TransactionsPage() {
  const { user } = useAuth()

  return (
    <>
      <PageHeader title="Transactions" description="Everything you earned and spent." />
      <TransactionsSection key={user.id} validUser />
    </>
  )
}
