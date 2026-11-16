import { Link } from 'react-router'
import Dialog from './Dialog.jsx'
import { Empty } from './AsyncState.jsx'

const SEVERITY_LABELS = { high: 'Needs attention', medium: 'Coming up', low: 'For your information' }

// The list behind the bell (MS-102): what needs attention right now, most
// serious first (the backend sorts it). Each alert links to the page where it
// can be dealt with, and can be dismissed. Dismissing only hides it in this
// browser; the alert goes away for real when its cause is fixed (the bill is
// paid, the budget is raised).
export default function AlertsDialog({ alerts, onDismiss, onClose }) {
  return (
    <Dialog title="Alerts" onClose={onClose}>
      {alerts.length === 0 ? (
        <Empty
          message="Nothing needs your attention."
          hint="Budgets close to their limit, bills that are due and goals that are behind show up here."
        />
      ) : (
        <ul className="alert-list">
          {alerts.map((alert) => (
            <li key={alert.key} className={`alert-item alert-${alert.severity}`}>
              <div>
                {/* Said in words as well as colour, so colour is never the
                    only cue. */}
                <p className="mono-tag">{SEVERITY_LABELS[alert.severity]}</p>
                <p className="alert-title">{alert.title}</p>
                <p className="muted small">{alert.detail}</p>
              </div>
              <div className="alert-actions">
                <Link to={alert.link} className="button ghost small" onClick={onClose}>
                  Open
                </Link>
                <button type="button" className="ghost small" onClick={() => onDismiss(alert.key)}>
                  Dismiss
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Dialog>
  )
}
