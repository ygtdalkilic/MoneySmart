export default function SpendingSummaryCard({
  summary,
  loading,
  error,
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-title-group">
          <p className="mono-tag">Monthly Analysis</p>
          <h2>Spending summary</h2>
        </div>
      </div>

      {loading && (
        <p className="muted small">
          Loading your spending summary...
        </p>
      )}

      {!loading && error && (
        <p className="muted small">
          Your spending summary isn't available right now.
        </p>
      )}

      {!loading && !error && !summary && (
        <p className="muted small">
          Not enough spending history yet to create a summary.
        </p>
      )}

      {!loading && !error && summary && (
        <div style={{ background: 'var(--surface-alt)', padding: '14px 16px', borderRadius: '12px', border: '1px solid var(--border-subtle)' }}>
          <p style={{ fontSize: '14.5px', lineHeight: '1.6', color: 'var(--text-h)' }}>{summary}</p>
        </div>
      )}
    </section>
  )
}