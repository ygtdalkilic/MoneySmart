import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'

const IDLE = { state: 'loading', text: 'Checking…' }

// Shows whether the API and the NeonDB connection behind it are reachable.
export default function StatusPanel() {
  const [apiStatus, setApiStatus] = useState(IDLE)
  const [dbStatus, setDbStatus] = useState(IDLE)

  const check = useCallback(async () => {
    setApiStatus(IDLE)
    setDbStatus(IDLE)

    try {
      const res = await api.root()
      setApiStatus({ state: 'ok', text: res.message })
    } catch (err) {
      setApiStatus({ state: 'error', text: err.message })
    }

    try {
      const res = await api.healthDb()
      // "PostgreSQL 18.6 on x86_64-pc-linux-gnu, ..." -> "PostgreSQL 18.6"
      setDbStatus({ state: 'ok', text: res.version.split(' on ')[0] })
    } catch (err) {
      setDbStatus({ state: 'error', text: err.message })
    }
  }, [])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial fetch on mount
    check()
  }, [check])

  return (
    <section className="panel status-panel">
      <div className="panel-head">
        <h2>System status</h2>
        <button type="button" className="ghost" onClick={check}>
          Recheck
        </button>
      </div>
      <ul className="status-list">
        <StatusRow label="API" path="GET /" status={apiStatus} />
        <StatusRow label="Database" path="GET /health/db" status={dbStatus} />
      </ul>
    </section>
  )
}

function StatusRow({ label, path, status }) {
  return (
    <li>
      <span className={`dot dot-${status.state}`} aria-hidden="true" />
      <span className="status-label">{label}</span>
      <code>{path}</code>
      <span className="status-text">{status.text}</span>
    </li>
  )
}
