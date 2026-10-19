import { money } from '../format.js'

// Next month's estimate per category: the average of the last 3 full months.
// Styled to match the Kanso clean bento aesthetic.
export default function SpendingEstimateCard({ estimate, loading, error }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-title-group">
          <p className="mono-tag">Forecast</p>
          <h2>Next month estimate</h2>
        </div>
        {estimate?.available && (
          <span className="mono-tag" style={{ color: 'var(--text-h)' }}>
            3-mo avg
          </span>
        )}
      </div>

      {loading && (
        <p className="muted small">Loading your estimate...</p>
      )}

      {!loading && error && (
        <p className="muted small">
          Your estimate isn't available right now.
        </p>
      )}

      {!loading && !error && estimate && !estimate.available && (
        <p className="muted small">
          Not enough spending history yet to make an estimate. It needs at
          least one full month.
        </p>
      )}

      {!loading && !error && estimate?.available && estimate.categories.length === 0 && (
        <p className="muted small">
          No spending in the last few months, so there is nothing to estimate.
        </p>
      )}

      {!loading && !error && estimate?.available && (
        <div className="activity-feed">
          {estimate.categories.map((c) => (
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
      )}
    </section>
  )
}
