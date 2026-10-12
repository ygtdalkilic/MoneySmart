export default function SpendingSummaryCard({
  summary,
  loading,
  error,
}) {
  return (
    <section className="panel">
      <h2>Spending summary</h2>

      {loading && (
        <p className="muted">
          Loading your spending summary...
        </p>
      )}

      {!loading && error && (
        <p className="muted">
          Your spending summary isn't available right now.
        </p>
      )}

      {!loading && !error && !summary && (
        <p className="muted">
          Not enough spending history yet to create a summary.
        </p>
      )}

      {!loading && !error && summary && (
        <p>{summary}</p>
      )}
    </section>
  )
}