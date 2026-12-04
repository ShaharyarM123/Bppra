import { useState } from 'react'

const whenFormat = new Intl.DateTimeFormat(undefined, {
  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
})

const fmtWhen = (iso) => {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? String(iso).slice(0, 16) : whenFormat.format(d)
}

const LOG_STATUS = {
  sent: { icon: '✅', label: 'Sent', cls: 'sent' },
  skipped: { icon: '⏳', label: 'Skipped', cls: 'pending' },
  failed: { icon: '❌', label: 'Failed', cls: 'failed' },
}

// 🔔 Alerts tab — keyword rules banayein; agent ko matching nayi cheez mili
// to seedha email chala jata hai. Jobs aur Notices ke rules alag hain.
export default function AlertRules({ alerts, kind = 'job', options = [], optionLabel = 'category' }) {
  const { rules, log, meta, error, loading, busy, create, remove } = alerts
  const [keywords, setKeywords] = useState('')
  const [filter, setFilter] = useState('')
  const [email, setEmail] = useState('')
  const [msg, setMsg] = useState(null) // { ok, text }

  const what = kind === 'notice' ? 'notice' : 'job'
  const plural = kind === 'notice' ? 'notices' : 'jobs'

  const submit = async (event) => {
    event.preventDefault()
    const kw = keywords.trim()
    if (!kw && !filter) {
      setMsg({ ok: false, text: 'Type at least one keyword, or pick a ' + optionLabel + '.' })
      return
    }
    setMsg(null)
    try {
      await create({ keywords: kw, filter, email: email.trim() })
      setKeywords('')
      setFilter('')
      setEmail('')
      setMsg({
        ok: true,
        text: `✓ Alert active — emails go to ${email.trim() || 'the site address in the banner'} whenever a new ${what} matches.`,
      })
    } catch (problem) {
      setMsg({ ok: false, text: problem.message || 'Could not create the alert' })
    }
  }

  const del = async (id) => {
    setMsg(null)
    try {
      await remove(id)
      setMsg({ ok: true, text: '✓ Alert removed.' })
    } catch (problem) {
      setMsg({ ok: false, text: problem.message || 'Could not remove the alert' })
    }
  }

  return (
    <div className="alert-pane">
      <div className="feed-bar" role="status" aria-live="polite">
        <span className={`feed-dot ${error ? 'off' : 'on'}`} aria-hidden="true" />
        <span className="feed-state">
          {error
            ? 'Could not reach alerts'
            : loading
              ? 'Loading alerts…'
              : `${rules.length} alert${rules.length === 1 ? '' : 's'} · ${log.filter((l) => l.status === 'sent').length} emails sent`}
        </span>
        {meta.email_configured ? (
          <span className="feed-run">📧 Email on → {meta.email_to}</span>
        ) : (
          <span className="feed-run">
            📧 Email not set — configure SMTP (.env.example) to receive alerts
          </span>
        )}
      </div>

      <form className="alert-create" onSubmit={submit}>
        <b>🔔 New alert for {plural}</b>
        <p>
          The agent checks every run — when a new {what} matches your keywords,
          an email is sent to the address below (leave empty to use the site
          address shown in the banner).
        </p>
        <div className="alert-create-row">
          <input
            type="text"
            placeholder={kind === 'notice'
              ? 'Keywords, e.g. solar, water supply, audit…'
              : 'Keywords, e.g. software engineer, developer, IT…'}
            value={keywords}
            onChange={(e) => setKeywords(e.target.value)}
            maxLength={300}
            aria-label="Alert keywords"
          />
          {options.length > 0 && (
            <select
              className="f-select"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              aria-label={`Filter by ${optionLabel}`}
            >
              <option value="">Any {optionLabel}</option>
              {options.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
          )}
          <button type="submit" disabled={busy}>
            {busy ? '…' : '＋ Create alert'}
          </button>
        </div>
        <label className="alert-to-row">
          <span>Send to</span>
          <input
            type="email"
            className="alert-to"
            placeholder="your email (leave empty for the site address above)"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            maxLength={254}
            aria-label="Email address to receive this alert"
          />
        </label>
        {msg && (
          <span className={`alert-msg${msg.ok ? ' ok' : ' err'}`} aria-live="polite">
            {msg.text}
          </span>
        )}
      </form>

      {rules.length === 0 && !loading && (
        <div className="feed-empty">
          <b>No alerts yet.</b>
          <p>
            Type keywords above (e.g. “software engineer”) and hit{' '}
            <b>Create alert</b> — the agent will email you the moment a matching{' '}
            {what} is scraped.
          </p>
        </div>
      )}

      {rules.length > 0 && (
        <div className="remind-list alert-list">
          {rules.map((r) => (
            <div className="remind-row alert-row" key={r.id}>
              <span className="remind-status sent">🔔 Active</span>
              <div className="remind-body">
                <b>
                  {r.keywords
                    ? r.keywords.split(',').map((k) => k.trim()).filter(Boolean).join(' · ')
                    : `All ${plural}`}
                </b>
                <span className="remind-when">
                  {r.filter ? `Only: ${r.filter} ` : ''}
                  {r.filter ? '· ' : ''}
                  📧 {r.email || 'site default'} · {r.matches} email
                  {r.matches === 1 ? '' : 's'} sent
                  {r.last_match_at ? ` · last ${fmtWhen(r.last_match_at)}` : ' · never matched yet'}
                </span>
              </div>
              <button
                type="button"
                className="feed-refresh remind-cancel"
                disabled={busy}
                onClick={() => del(r.id)}
              >
                Delete
              </button>
            </div>
          ))}
        </div>
      )}

      {log.length > 0 && (
        <div className="alert-log">
          <b>Recent emails</b>
          <div className="remind-list alert-list">
            {log.slice(0, 15).map((entry) => {
              const status = LOG_STATUS[entry.status] || LOG_STATUS.skipped
              return (
                <div className="remind-row alert-row" key={entry.id}>
                  <span className={`remind-status ${status.cls}`}>
                    {status.icon} {status.label}
                  </span>
                  <div className="remind-body">
                    {entry.url ? (
                      <a href={entry.url} target="_blank" rel="noreferrer noopener">
                        {entry.title}
                      </a>
                    ) : (
                      <b>{entry.title}</b>
                    )}
                    <span className="remind-when">
                      {fmtWhen(entry.created_at)}
                      {entry.matched ? ` · matched “${entry.matched}”` : ''}
                      {entry.status !== 'sent' ? ` · ${entry.message}` : ''}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
