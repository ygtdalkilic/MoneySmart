import { useEffect } from 'react'

export default function PageHeader({ title, description, tag, action }) {
  useEffect(() => {
    document.title = `${title} · MoneySmart`
  }, [title])

  return (
    <header className="page-header">
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '16px', flexWrap: 'wrap' }}>
        <div>
          {tag && <p className="mono-tag" style={{ marginBottom: '6px' }}>{tag}</p>}
          <h1>{title}</h1>
          {description && <p className="muted" style={{ marginTop: '4px' }}>{description}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
    </header>
  )
}
