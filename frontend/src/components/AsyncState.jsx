// MS-037: the one place that decides how every screen says "loading",
// "nothing here yet" and "that went wrong".
//
// Before this, each page wrote its own wording and markup, so the app said
// "Loading…", "Loading dashboard…" and "Loading your estimate..." in three
// different styles, and an error was sometimes a red box and sometimes a grey
// sentence. Use these components instead of writing the state by hand.
//
// Wording rules, so the whole app reads the same way:
//   loading   "Loading <what>…"          what is lower case and plural
//   empty     "<Nothing> yet." + a hint  on what to do about it
//   error     the backend's own message, plus a Try again button
//
// The ellipsis is the single character "…", not three dots.

// Announced to screen readers, which otherwise see a silent swap of content.
const LIVE = { role: 'status', 'aria-live': 'polite' }

export function Loading({ what = 'data', inline = false }) {
  const text = `Loading ${what}…`
  if (inline) {
    return (
      <span className="state-inline muted small" {...LIVE}>
        {text}
      </span>
    )
  }
  return (
    <p className="state state-loading" {...LIVE}>
      {text}
    </p>
  )
}

export function Empty({ message, hint, action }) {
  return (
    <div className="empty">
      <p className="empty-message">{message}</p>
      {hint && <p className="empty-hint small">{hint}</p>}
      {action}
    </div>
  )
}

// `message` is whatever the backend or the fetch wrapper reported; api.js
// already turns an unreachable backend into a sentence a person can act on.
export function ErrorNote({ message, onRetry, retryLabel = 'Try again' }) {
  return (
    <div className="error" role="alert">
      <p className="error-message">{message}</p>
      {onRetry && (
        <button type="button" className="ghost small error-retry" onClick={onRetry}>
          {retryLabel}
        </button>
      )}
    </div>
  )
}

// The three states in the order a screen meets them, so a section body is one
// element instead of three chained conditions. `children` renders only once
// the data has arrived and is not empty.
//
//   <AsyncState loading={loading} error={error} isEmpty={rows.length === 0}
//               what="budgets" emptyMessage="No budgets yet."
//               onRetry={load}>
//     {rows.map(...)}
//   </AsyncState>
export default function AsyncState({
  loading,
  error,
  isEmpty = false,
  what = 'data',
  emptyMessage,
  emptyHint,
  emptyAction,
  onRetry,
  children,
}) {
  // An error wins over a stale list: showing rows under a red box suggests
  // they are current when the refresh that failed was meant to replace them.
  if (error) return <ErrorNote message={error} onRetry={onRetry} />
  if (loading) return <Loading what={what} />
  if (isEmpty) {
    return <Empty message={emptyMessage} hint={emptyHint} action={emptyAction} />
  }
  return children
}
