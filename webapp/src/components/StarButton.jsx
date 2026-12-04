export default function StarButton({ on, onToggle, label = 'job' }) {
  return (
    <button
      type="button"
      className={`star-btn${on ? ' on' : ''}`}
      aria-pressed={on}
      aria-label={on ? `Remove this ${label} from saved` : `Save this ${label}`}
      title={on ? 'Saved — click to remove' : 'Save'}
      onClick={(event) => {
        event.preventDefault()
        event.stopPropagation()
        onToggle()
      }}
    >
      {on ? '★' : '☆'}
    </button>
  )
}
