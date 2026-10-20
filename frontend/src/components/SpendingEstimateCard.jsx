import { money } from '../format.js'
import AsyncState from './AsyncState.jsx'

// MS-054: next month's estimate per category, the average of the last 3 full
// months. It describes what was spent; it never tells the user what to do.
export default function SpendingEstimateCard({ estimate, loading, error }) {
  // `available: false` means the backend had too little history to average.
  const noHistory = !loading && !error && estimate && !estimate.available
  const categories = estimate?.categories ?? []

  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-title-group">
          <p className="mono-tag">Forecast</p>
          <h2>Next month estimate</h2>
        </div>
        {estimate?.available && categories.length > 0 && (
          <span className="mono-tag" style={{ color: 'var(--text-h)' }}>
            3-mo avg
          </span>
        )}
      </div>

      <AsyncState
        loading={loading}
        error={error}
        isEmpty={noHistory || categories.length === 0}
        what="your estimate"
        emptyMessage={
          noHistory ? 'No estimate yet.' : 'Nothing to estimate.'
        }
        emptyHint={
          noHistory
            ? 'It needs at least one full month of spending to average.'
            : 'There was no spending in the last few months.'
        }
      >
        <div className="activity-feed">
          {categories.map((c) => (
            <div key={c.category} className="activity-row">
              <div className="activity-icon sand">
                {c.category.slice(0, 2).toUpperCase()}
              </div>

              <div className="activity-content">
                <p className="activity-title">{c.category}</p>
                <p className="activity-meta">{c.reason}</p>
              </div>

              <p className="activity-amount negative">{money(c.estimate)}</p>
            </div>
          ))}
        </div>
      </AsyncState>
    </section>
  )
}
