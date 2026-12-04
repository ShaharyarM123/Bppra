import { useState } from 'react'
import { API } from '../hooks/useJobs'

const KEY = 'hireloom.subEmail'

// Footer ka email subscription box — visitor email dale, Gmail digest aayega.
export default function SubscribeBox() {
  const [email, setEmail] = useState('')
  const [saved, setSaved] = useState(() => {
    try {
      return localStorage.getItem(KEY) || ''
    } catch {
      return ''
    }
  })
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null) // { ok, text }

  const post = async (path, body) => {
    const response = await fetch(API + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(data.error || 'HTTP ' + response.status)
    return data
  }

  const subscribe = async (event) => {
    event.preventDefault()
    const value = email.trim()
    if (!value) return
    setBusy(true)
    setMsg(null)
    try {
      const data = await post('/subscribe', { email: value, source: 'footer' })
      try {
        localStorage.setItem(KEY, data.subscriber?.email || value)
      } catch {
        // storage blocked — state abhi bhi kaam karegi
      }
      setSaved(data.subscriber?.email || value.toLowerCase())
      setEmail('')
      setMsg({
        ok: true,
        text: data.welcome_sent
          ? '✓ Subscribed — check your inbox for the confirmation email!'
          : '✓ Saved — alerts start once SMTP is configured (.env.example).',
      })
    } catch (error) {
      setMsg({ ok: false, text: error.message || 'Could not subscribe' })
    } finally {
      setBusy(false)
    }
  }

  const unsubscribe = async () => {
    setBusy(true)
    setMsg(null)
    try {
      await post('/unsubscribe', { email: saved })
      try {
        localStorage.removeItem(KEY)
      } catch {
        // ignore
      }
      setSaved('')
      setMsg({ ok: true, text: '✓ Unsubscribed — no more emails will be sent.' })
    } catch (error) {
      setMsg({ ok: false, text: error.message || 'Could not unsubscribe' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="f-sub">
      <b>📧 Job alerts on email</b>
      <p>Nayi government jobs milte hi seedha inbox me — free.</p>
      {saved ? (
        <div className="f-sub-done" aria-live="polite">
          <span>✓ Subscribed: <b>{saved}</b></span>
          <button type="button" onClick={unsubscribe} disabled={busy}>
            {busy ? '…' : 'Unsubscribe'}
          </button>
        </div>
      ) : (
        <form className="f-sub-form" onSubmit={subscribe}>
          <input
            type="email"
            required
            placeholder="you@gmail.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-label="Email address for job alerts"
          />
          <button type="submit" disabled={busy}>
            {busy ? '…' : 'Subscribe'}
          </button>
        </form>
      )}
      {msg && (
        <span className={`f-sub-msg${msg.ok ? ' ok' : ' err'}`} aria-live="polite">
          {msg.text}
        </span>
      )}
    </div>
  )
}
