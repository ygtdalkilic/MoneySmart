import { useState } from 'react'
import { Link } from 'react-router'
import { IconCheck } from './Icons.jsx'

const HIDDEN_KEY = 'moneysmart.getStartedHidden'

// What a new account sees first (MS-133). Without it, the first screen is a
// page of zeros with nothing saying where to begin.
//
// Nothing is stored about progress: each step is ticked from the data the
// dashboard has already loaded, so it can never disagree with reality. The
// card goes away by itself once all three are done, or when it is closed.
//
// `alwaysShow` is for an account with nothing in it at all, where these steps
// are the whole page: hiding them there would leave the page blank.
export default function GetStarted({
  hasTransactions,
  hasBudget,
  hasBillOrGoal,
  onAdd,
  alwaysShow = false,
}) {
  const [hidden, setHidden] = useState(() => {
    try {
      return localStorage.getItem(HIDDEN_KEY) === 'yes'
    } catch {
      return false
    }
  })

  const steps = [
    {
      done: hasTransactions,
      title: 'Record your first transaction',
      detail: 'Your pay, or the last thing you bought. You can also import a file from your bank.',
      action: (
        <>
          <button type="button" className="ghost small" onClick={onAdd}>
            Add one
          </button>
          <Link to="/transactions?import=1" className="button ghost small">
            Import a file
          </Link>
        </>
      ),
    },
    {
      done: hasBudget,
      title: 'Set a budget',
      detail: 'A monthly limit for one category, such as Dining. The app shows how much of it is left.',
      action: (
        <Link to="/budgets?add=1" className="button ghost small">
          Set a budget
        </Link>
      ),
    },
    {
      done: hasBillOrGoal,
      title: 'Add a bill or a saving goal',
      detail: 'A bill reminds you before rent or a subscription is due. A goal tracks what you are saving toward.',
      action: (
        <>
          <Link to="/bills?add=1" className="button ghost small">
            Add a bill
          </Link>
          <Link to="/goals?add=1" className="button ghost small">
            Set a goal
          </Link>
        </>
      ),
    },
  ]

  const doneCount = steps.filter((step) => step.done).length
  if ((hidden && !alwaysShow) || doneCount === steps.length) return null

  function hide() {
    try {
      localStorage.setItem(HIDDEN_KEY, 'yes')
    } catch {
      // Hidden for this visit only.
    }
    setHidden(true)
  }

  return (
    <section className="panel get-started">
      <div className="panel-head">
        <div className="panel-title-group">
          <h2>Get started</h2>
          <p className="muted small">
            {doneCount} of {steps.length} done
          </p>
        </div>
        {!alwaysShow && (
          <button type="button" className="ghost small" onClick={hide}>
            Hide
          </button>
        )}
      </div>
      <ol className="get-started-steps">
        {steps.map((step) => (
          <li key={step.title} className={step.done ? 'done' : ''}>
            <span className="step-mark" aria-hidden="true">
              {step.done && <IconCheck size={14} />}
            </span>
            <div className="step-text">
              <p className="step-title">
                {step.title}
                {step.done && <span className="visually-hidden"> (done)</span>}
              </p>
              <p className="muted small">{step.detail}</p>
            </div>
            {!step.done && <div className="step-actions">{step.action}</div>}
          </li>
        ))}
      </ol>
    </section>
  )
}
