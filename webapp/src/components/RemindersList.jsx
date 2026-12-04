const STATUS = {
  pending: { icon: '⏳', label: 'Pending', cls: 'pending' },
  sending: { icon: '📤', label: 'Sending', cls: 'pending' },
  sent: { icon: '✅', label: 'Sent', cls: 'sent' },
  cancelled: { icon: '🚫', label: 'Cancelled', cls: 'muted' },
  failed: { icon: '❌', label: 'Failed', cls: 'failed' },
}

const whenFormat = new Intl.DateTimeFormat(undefined, {
  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
})

const fmtWhen = (iso) => {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? String(iso).slice(0, 16) : whenFormat.format(d)
}

// ⏰ Reminders tab — pending/sent list, email status banner aur cancel.
export default function RemindersList({ reminders, what = 'job' }) {
  const { items, meta, error, loading, busy, cancel } = reminders

  const pending = items.filter((r) => r.status === 'pending' || r.status === 'sending')

  return (
    <div className="remind-pane">
      <div className="feed-bar" role="status" aria-live="polite">
        <span className={`feed-dot ${error ? 'off' : 'on'}`} aria-hidden="true" />
        <span className="feed-state">
          {error
            ? 'Could not reach reminders'
            : loading
              ? 'Loading reminders…'
              : `${pending.length} pending · ${items.length} total`}
        </span>
        {meta.email_configured ? (
          <span className="feed-run">📧 Email on → {meta.email_to}</span>
        ) : (
          <span className="feed-run">
            📧 Email set nahi — desktop popup · .env.example dekhein
          </span>
        )}
      </div>

      {items.length === 0 && !loading && (
        <div className="feed-empty">
          <b>Abhi koi reminder nahi.</b>
          <p>
            Kisi {what} card par <b>⏰</b> dabayein — time chunein, reminder Gmail
            email par yaad aayega.
          </p>
        </div>
      )}

      {items.length > 0 && (
        <div className="remind-list">
          {items.map((r) => {
            const status = STATUS[r.status] || STATUS.pending
            return (
              <div className="remind-row" key={r.id}>
                <span className={`remind-status ${status.cls}`}>
                  {status.icon} {status.label}
                </span>
                <div className="remind-body">
                  {r.url ? (
                    <a href={r.url} target="_blank" rel="noreferrer noopener">{r.title}</a>
                  ) : (
                    <b>{r.title}</b>
                  )}
                  <span className="remind-when">
                    {r.status === 'pending' || r.status === 'sending'
                      ? `Yaad dilana: ${fmtWhen(r.remind_at)}`
                      : r.status === 'sent'
                        ? `Bheja: ${fmtWhen(r.sent_at)}`
                        : `Time: ${fmtWhen(r.remind_at)}`}
                    {r.kind === 'notice' ? ' · notice' : ' · job'}
                    {r.channel === 'email' ? ' · 📧 email' : r.channel === 'desktop' ? ' · 🖥 desktop' : ''}
                    {r.note ? ` · “${r.note}”` : ''}
                  </span>
                </div>
                {(r.status === 'pending' || r.status === 'sending') && (
                  <button
                    type="button"
                    className="feed-refresh remind-cancel"
                    disabled={busy}
                    onClick={() => cancel(r.id)}
                  >
                    Cancel
                  </button>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
