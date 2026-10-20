import { Empty } from './AsyncState.jsx'

// Lists recent API calls so it is easy to see which endpoint each action hits.
export default function RequestLog({ entries, onClear }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>API activity</h2>
        {entries.length > 0 && (
          <button type="button" className="ghost" onClick={onClear}>
            Clear
          </button>
        )}
      </div>
      {entries.length === 0 ? (
        <Empty message="No requests yet." />
      ) : (
        <ol className="request-log">
          {entries.map((e) => (
            <li key={e.id}>
              <span className={`http-status ${statusClass(e.status)}`}>
                {e.status || 'ERR'}
              </span>
              <code>
                {e.method} {e.path}
              </code>
              <span className="muted">{e.ms} ms</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

function statusClass(status) {
  if (status >= 200 && status < 300) return 'ok'
  if (status >= 400 && status < 500) return 'warn'
  return 'fail'
}
