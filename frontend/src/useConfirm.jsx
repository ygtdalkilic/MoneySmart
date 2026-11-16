import { useState } from 'react'
import Dialog from './components/Dialog.jsx'

// "Are you sure?" in the app's own style, instead of the browser's
// window.confirm box (which looks foreign, cannot say what the button does,
// and is blocked inside some installed phone apps).
//
//   const [confirmDialog, confirm] = useConfirm()
//   ...
//   if (await confirm({ title: 'Delete this budget?', detail: 'Its expenses are kept.',
//                       action: 'Delete', danger: true })) { ... }
//   ...
//   return <>{confirmDialog} ...</>
export function useConfirm() {
  const [question, setQuestion] = useState(null)

  // Resolves to true when the user presses the action button, false when
  // they cancel, press Escape or click away.
  const confirm = (options) =>
    new Promise((resolve) => setQuestion({ ...options, resolve }))

  function answer(value) {
    question.resolve(value)
    setQuestion(null)
  }

  const dialog = question && (
    <Dialog title={question.title} onClose={() => answer(false)}>
      {question.detail && <p className="dialog-detail">{question.detail}</p>}
      <div className="form-actions">
        <button type="button" className="ghost" onClick={() => answer(false)}>
          Cancel
        </button>
        <button
          type="button"
          className={question.danger ? 'danger' : ''}
          onClick={() => answer(true)}
          autoFocus
        >
          {question.action ?? 'Confirm'}
        </button>
      </div>
    </Dialog>
  )

  return [dialog, confirm]
}
