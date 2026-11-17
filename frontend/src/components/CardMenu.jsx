import { useEffect, useRef } from 'react'
import { IconMore } from './Icons.jsx'

// The "⋯" button on a card, holding the actions people use less often
// (pause, edit, delete), so a card shows one main action and stays on one
// row. Built on the browser's own <details>: it opens and closes with a click
// or the keyboard with no extra code. The only addition is closing it when
// the user clicks anywhere else, or after picking an item.
//
//   <CardMenu label="More actions for Netflix" items={[
//     { label: 'Edit', onSelect: edit },
//     { label: 'Delete', onSelect: remove, danger: true },
//   ]} />
export default function CardMenu({ label, items, disabled = false }) {
  const ref = useRef(null)

  useEffect(() => {
    function closeIfOutside(e) {
      if (ref.current?.open && !ref.current.contains(e.target)) ref.current.open = false
    }
    document.addEventListener('click', closeIfOutside)
    return () => document.removeEventListener('click', closeIfOutside)
  }, [])

  function pick(item) {
    ref.current.open = false
    item.onSelect()
  }

  return (
    <details ref={ref} className="card-menu">
      <summary
        className="ghost icon-button card-menu-button"
        aria-label={label}
        title="More"
        aria-disabled={disabled}
        onClick={(e) => disabled && e.preventDefault()}
      >
        <IconMore size={18} />
      </summary>
      <div className="card-menu-list" role="menu">
        {items.map((item) => (
          <button
            key={item.label}
            type="button"
            role="menuitem"
            className={`card-menu-item${item.danger ? ' danger-text' : ''}`}
            onClick={() => pick(item)}
          >
            {item.label}
          </button>
        ))}
      </div>
    </details>
  )
}
