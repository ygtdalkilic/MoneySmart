import { useAuth } from '../auth/authContext.js'
import GoalsSection from '../components/GoalsSection.jsx'
import PageHeader from '../components/PageHeader.jsx'

export default function GoalsPage() {
  const { user } = useAuth()

  return (
    <>
      <PageHeader title="Saving goals" description="What you are saving toward, and how far along you are." />
      <GoalsSection key={user.id} validUser />
    </>
  )
}
