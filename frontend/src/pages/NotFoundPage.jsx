import { useEffect } from 'react'
import { Link } from 'react-router'

export default function NotFoundPage() {
  useEffect(() => {
    document.title = 'Page not found · MoneySmart'
  }, [])

  return (
    <main className="auth-page">
      <section className="panel auth-card">
        <h1>Page not found</h1>
        <p className="muted small">That address does not match any page.</p>
        <p className="small">
          <Link to="/">Go to MoneySmart</Link>
        </p>
      </section>
    </main>
  )
}
