import AsyncState from './AsyncState.jsx'

// MS-035: the plain-language spending summary from GET /spending-summary.
// `summary` is null when the backend has nothing to compare against yet, and
// `error` is set when the summary could not be fetched at all. Both are shown
// as a calm sentence, never as a failure the user has to act on: the summary
// is extra context, not something the rest of the page depends on.
export default function SpendingSummaryCard({ summary, loading, error }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-title-group">
          <p className="mono-tag">Monthly Analysis</p>
          <h2>Spending summary</h2>
        </div>
      </div>

      <AsyncState
        loading={loading}
        error={error}
        isEmpty={!summary}
        what="your spending summary"
        emptyMessage="No summary yet."
        emptyHint="It needs last month's spending to compare this month against."
      >
        <div className="summary-callout">
          <p>{summary}</p>
        </div>
      </AsyncState>
    </section>
  )
}
