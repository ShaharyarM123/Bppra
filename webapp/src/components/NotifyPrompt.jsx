export default function NotifyPrompt({ show, onAllow, onDismiss }) {
  if (!show) return null
  return (
    <div className="np-backdrop" role="presentation" onClick={onDismiss}>
      <div
        className="np-card"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="np-title"
        aria-describedby="np-desc"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="np-ico" aria-hidden="true">
          🔔
        </div>
        <h3 id="np-title">Get new job alerts</h3>
        <p id="np-desc">
          Get notifications for new jobs, even when the HireLoom tab is closed.
          You can turn alerts off in the jobs feed.
        </p>
        <div className="np-actions">
          <button className="cta primary" onClick={onAllow}>
            Allow notifications
          </button>
          <button className="np-later" onClick={onDismiss}>
            Not now
          </button>
        </div>
      </div>
    </div>
  )
}
