import { useEffect, useState } from 'react'
import { useEmailVerify } from '../hooks/useEmailVerify'
import ConfirmPopup from './ConfirmPopup'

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

// 🔔 Alerts tab — keyword rules banayein. Har rule ka email pehle
// 1-minute verification code se verify hota hai (bagair ke rule nahi banta).
// Jobs aur Notices ke rules alag hain.
export default function AlertRules({ alerts, kind = 'job', options = [], optionLabel = 'category' }) {
  const { rules, log, error, loading, busy, create, remove } = alerts
  const { verified, sending, checking, sendCode, checkCode, forget, tokenFor } =
    useEmailVerify()

  const [keywords, setKeywords] = useState('')
  const [filter, setFilter] = useState('')
  const [email, setEmail] = useState(verified ? verified.email : '')
  const [codeSent, setCodeSent] = useState(false)
  const [code, setCode] = useState('')
  const [left, setLeft] = useState(0) // seconds bache hue (1-min expiry)
  const [confirmId, setConfirmId] = useState(null) // delete popup
  const [msg, setMsg] = useState(null) // { ok, text }

  const what = kind === 'notice' ? 'notice' : 'job'
  const plural = kind === 'notice' ? 'notices' : 'jobs'
  const value = email.trim().toLowerCase()
  const isVerified = !!tokenFor(value)

  // Countdown — code 1 minute me expire hota hai.
  useEffect(() => {
    if (left <= 0) return undefined
    const timer = setInterval(() => setLeft((n) => Math.max(0, n - 1)), 1000)
    return () => clearInterval(timer)
  }, [left])

  const send = async () => {
    if (!value) {
      setMsg({ ok: false, text: 'Enter your email first.' })
      return
    }
    setMsg(null)
    try {
      const data = await sendCode(value)
      setCodeSent(true)
      setCode('')
      setLeft(Number(data.expires_in) || 60)
      setMsg({
        ok: true,
        text: `✓ Code sent to ${value} — check your inbox (expires in 1 minute).`,
      })
    } catch (problem) {
      setMsg({ ok: false, text: problem.message || 'Could not send the code' })
    }
  }

  const verifyCode = async () => {
    setMsg(null)
    try {
      await checkCode(value, code)
      setCodeSent(false)
      setCode('')
      setLeft(0)
      setMsg({ ok: true, text: `✓ ${value} verified — ready to save.` })
    } catch (problem) {
      setMsg({ ok: false, text: problem.message || 'Wrong code' })
    }
  }

  const submit = async (event) => {
    event.preventDefault()
    const kw = keywords.trim()
    if (!kw && !filter) {
      setMsg({ ok: false, text: 'Type at least one keyword, or pick a ' + optionLabel + '.' })
      return
    }
    if (!value) {
      setMsg({ ok: false, text: 'Enter the email that should receive this alert.' })
      return
    }
    if (!isVerified) {
      setMsg({
        ok: false,
        text: 'Verify your email first — enter the 6-digit code we sent (or press “Send code”).',
      })
      if (!codeSent) send()
      return
    }
    setMsg(null)
    try {
      await create({
        keywords: kw,
        filter,
        email: value,
        email_token: tokenFor(value),
      })
      setKeywords('')
      setFilter('')
      setMsg({
        ok: true,
        text: `✓ Alert active — new matching ${what}s will be emailed to ${value}.`,
      })
    } catch (problem) {
      setMsg({ ok: false, text: problem.message || 'Could not create the alert' })
    }
  }

  // Delete confirm — OK par rule plus uska email DB se forget ho jata hai.
  const doDelete = async () => {
    const rule = rules.find((r) => r.id === confirmId)
    setMsg(null)
    try {
      await remove(confirmId)
      setConfirmId(null)
      // Agar is email ka koi aur rule nahi bacha to local token bhi hatao.
      const emailUsed = rule ? (rule.email || '').toLowerCase() : ''
      if (emailUsed && !rules.some(
        (r) => r.id !== confirmId && (r.email || '').toLowerCase() === emailUsed,
      )) {
        forget()
        if (value === emailUsed) setEmail('')
      }
      setMsg({ ok: true, text: '✓ Alert removed — its email was removed from the database too.' })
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
      </div>

      <form className="alert-create" onSubmit={submit}>
        <b>🔔 New alert for {plural}</b>
        <p>
          The agent checks every run — enter your email, verify it once with
          the 6-digit code we send, and every matching new {what} lands in
          your inbox.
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
          <button type="submit" disabled={busy || checking}>
            {busy ? '…' : '＋ Create alert'}
          </button>
        </div>

        <label className="alert-to-row">
          <span>Send to</span>
          <input
            type="email"
            className="alert-to"
            placeholder="your email (verification code required)"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value)
              setMsg(null)
            }}
            maxLength={254}
            aria-label="Email address to receive this alert"
          />
          {value && isVerified ? (
            <span className="alert-verified">✓ Verified</span>
          ) : (
            <button
              type="button"
              className="alert-send"
              onClick={send}
              disabled={sending || !value}
            >
              {sending ? '…' : codeSent && left > 0 ? 'Resend code' : 'Send code'}
            </button>
          )}
        </label>

        {value && !isVerified && codeSent && (
          <div className="alert-code-row">
            <input
              type="text"
              inputMode="numeric"
              pattern="[0-9]*"
              className="alert-code"
              placeholder="6-digit code"
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              maxLength={6}
              aria-label="Verification code"
            />
            <button
              type="button"
              onClick={verifyCode}
              disabled={checking || code.length !== 6}
            >
              {checking ? '…' : 'Verify'}
            </button>
            <span className={`alert-expiry${left <= 0 ? ' off' : ''}`}>
              {left > 0 ? `⏱ ${left}s` : 'expired — resend'}
            </span>
          </div>
        )}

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
            Type keywords above (e.g. “software engineer”), verify your email
            with the code we send, and hit <b>Create alert</b> — the agent
            will email you the moment a matching {what} is scraped.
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
                  📧 {r.email || 'site address'} · {r.matches} email
                  {r.matches === 1 ? '' : 's'} sent
                  {r.last_match_at ? ` · last ${fmtWhen(r.last_match_at)}` : ' · never matched yet'}
                </span>
              </div>
              <button
                type="button"
                className="feed-refresh remind-cancel"
                disabled={busy}
                onClick={() => setConfirmId(r.id)}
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

      <ConfirmPopup
        open={confirmId !== null}
        title="Delete this alert?"
        message={
          'Do you want to proceed? The rule will be removed and its email'
          + ' deleted from the database — to use it again you will need to'
          + ' verify it with a new code.'
        }
        confirmLabel="Yes, delete"
        busy={busy}
        onConfirm={doDelete}
        onCancel={() => setConfirmId(null)}
      />
    </div>
  )
}
