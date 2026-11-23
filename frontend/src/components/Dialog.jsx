import { useEffect, useRef } from 'react'
import { IconClose } from './Icons.jsx'

// A window on top of the page, built on the browser's own <dialog>. The
// browser does the hard parts for free: the page behind cannot be clicked or
// tabbed into, Escape closes it, and focus goes back to the button that
// opened it. On a phone it slides up from the bottom as a sheet (App.css).
export default function Dialog({ title, onClose, children, wide = false }) {
  const ref = useRef(null)

  useEffect(() => {
    const dialog = ref.current
    if (!dialog.open) dialog.showModal()
    return () => dialog.close()
  }, [])

  return (
    <dialog
      ref={ref}
      className={`dialog${wide ? ' dialog-wide' : ''}`}
      aria-label={title}
      // Escape fires "cancel"; closing goes through onClose so the parent's
      // state always matches what is on screen.
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      // A click on the dimmed area around the box lands on the <dialog>
      // itself; a click inside lands on a child.
      onClick={(e) => {
        if (e.target === ref.current) onClose()
      }}
    >
      <div className="dialog-box">
        <header className="dialog-head">
          <h2>{title}</h2>
          <button type="button" className="ghost icon-button" onClick={onClose} aria-label="Close">
            <IconClose size={18} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  )
}
