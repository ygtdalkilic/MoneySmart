import { useEffect } from 'react'

export default function PageHeader({ title, description }) {
  useEffect(() => {
    document.title = `${title} · MoneySmart`
  }, [title])

  return (
    <header className="page-header">
      <h1>{title}</h1>
      {description && <p className="muted">{description}</p>}
    </header>
  )
}
