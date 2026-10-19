import { money } from '../format.js'

// Next month's estimate per category: the average of the last 3 full months.
// It describes the numbers; it never tells the user what to do.
export default function SpendingEstimateCard({ estimate, loading, error }) {
  return (
    <section className="panel">
      <h2>Next month estimate</h2>

      {loading && (
        <p className="muted">Loading your estimate...</p>
      )}

      {!loading && error && (
        <p className="muted">
          Your estimate isn't available right now.
        </p>
      )}

      {!loading && !error && estimate && !estimate.available && (
        <p className="muted">
          Not enough spending history yet to make an estimate. It needs at
          least one full month.
        </p>
      )}

      {!loading && !error && estimate?.available && estimate.categories.length === 0 && (
        <p className="muted">
          No spending in the last few months, so there is nothing to estimate.
        </p>
      )}

      {!loading && !error && estimate?.available &&
        estimate.categories.map((c) => (
          <div key={c.category} className="dashboard-transaction">
            <div>
              <strong>{c.category}</strong>
              <p className="muted small">{c.reason}</p>
            </div>

            <strong>{money(c.estimate)}</strong>
          </div>
        ))}
    </section>
  )
}
