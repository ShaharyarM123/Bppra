import { useEffect, useState } from 'react'
import { API } from '../hooks/useJobs'
import { useEmailVerify } from '../hooks/useEmailVerify'
import ConfirmPopup from './ConfirmPopup'

const KEY = 'hireloom.subEmail'

// Footer ka email subscription box — email dale, 1-minute code se verify
// kare, uske baad har naye-jobs run ka digest aaye. Unsubscribe par email
// poori DB se remove (dobara verify karna parta hai).
export default function SubscribeBox() {
  const { verified, sending, checking, sendCode, checkCode, forget, tokenFor } =
    useEmailVerify()
  const [email, setEmail] = useState('')
  const [saved, setSaved] = useState(() => {
    try {
      return localStorage.getItem(KEY) || ''
    } catch {
      return ''
    }
  })
  const [stage, setStage] = useState('email') // 'email' | 'code'
  const [code, setCode] = useState('')
  const [left, setLeft] = useState(0)
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false) // unsubscribe popup
  const [msg, setMsg] = useState(null) // { ok, text }

  useEffect(() => {
    if (left <= 0) return undefined
    const timer = setInterval(() => setLeft((n) => Math.max(0, n - 1)), 1000)
    return () => clearInterval(timer)
  }, [left])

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

  const subscribe = async (value, token) => {
    const data = await post('/subscribe', {
      email: value,
      source: 'footer',
      email_token: token,
    })
    try {
      localStorage.setItem(KEY, data.subscriber?.email || value)
    } catch {
      // storage blocked — state abhi bhi kaam karegi
    }
    setSaved(data.subscriber?.email || value.toLowerCase())
    setEmail('')
    setStage('email')
    setCode('')
    setMsg({
      ok: true,
      text: data.welcome_sent
        ? '✓ Subscribed — check your inbox for the confirmation email!'
        : '✓ Subscribed — you will get the digest on every new-jobs run.',
    })
  }

  const submit = async (event) => {
    event.preventDefault()
    const value = email.trim().toLowerCase()
    if (!value) return
    setBusy(true)
    setMsg(null)
    try {
      const token = tokenFor(value)
      if (token) {
        await subscribe(value, token)
        return
      }
      // Pehli baar — pehle 1-minute verification code bhejo.
      const data = await sendCode(value)
      setStage('code')
      setCode('')
      setLeft(Number(data.expires_in) || 60)
      setMsg({
        ok: true,
        text: `✓ Code sent to ${value} — enter it below (expires in 1 minute).`,
      })
    } catch (error) {
      setMsg({ ok: false, text: error.message || 'Could not subscribe' })
    } finally {
      setBusy(false)
    }
  }

  const verifyAndSubscribe = async () => {
    const value = email.trim().toLowerCase()
    setBusy(true)
    setMsg(null)
    try {
      const record = await checkCode(value, code)
      await subscribe(value, record.token)
    } catch (error) {
      setMsg({ ok: false, text: error.message || 'Wrong code' })
    } finally {
      setBusy(false)
    }
  }

  // Unsubscribe confirm — OK par email DB se poori tarah remove.
  const doUnsubscribe = async () => {
    setBusy(true)
    setMsg(null)
    try {
      await post('/unsubscribe', { email: saved })
      try {
        localStorage.removeItem(KEY)
      } catch {
        // ignore
      }
      forget()
      setSaved('')
      setConfirming(false)
      setMsg({
        ok: true,
        text: '✓ Removed — your email was deleted from the database. No more emails.',
      })
    } catch (error) {
      setMsg({ ok: false, text: error.message || 'Could not unsubscribe' })
    } finally {
      setBusy(false)
    }
  }

  const value = email.trim().toLowerCase()

  return (
    <div className="f-sub">
      <b>📧 Job alerts on email</b>
      <p>Get new government jobs in your inbox as soon as they are scraped.</p>
      {saved ? (
        <div className="f-sub-done" aria-live="polite">
          <span>✓ Subscribed: <b>{saved}</b></span>
          <button type="button" onClick={() => setConfirming(true)} disabled={busy}>
            Unsubscribe
          </button>
        </div>
      ) : stage === 'code' ? (
        <div className="f-sub-verify">
          <span className="f-sub-hint">
            Enter the 6-digit code sent to <b>{value}</b>
            {left > 0 ? ` · ⏱ ${left}s` : ' · expired — resend'}
          </span>
          <div className="f-sub-code-row">
            <input
              type="text"
              inputMode="numeric"
              pattern="[0-9]*"
              placeholder="123456"
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              maxLength={6}
              aria-label="Verification code"
            />
            <button
              type="button"
              onClick={verifyAndSubscribe}
              disabled={busy || checking || code.length !== 6}
            >
              {busy || checking ? '…' : 'Verify & subscribe'}
            </button>
            <button
              type="button"
              className="f-sub-back"
              onClick={() => { setStage('email'); setCode(''); setMsg(null) }}
              disabled={busy}
            >
              ← Back
            </button>
          </div>
        </div>
      ) : (
        <form className="f-sub-form" onSubmit={submit}>
          <input
            type="email"
            required
            placeholder="you@gmail.com"
            value={email}
            onChange={(e) => { setEmail(e.target.value); setMsg(null) }}
            aria-label="Email address for job alerts"
          />
          <button type="submit" disabled={busy || sending}>
            {busy || sending ? '…' : 'Subscribe'}
          </button>
        </form>
      )}
      {msg && (
        <span className={`f-sub-msg${msg.ok ? ' ok' : ' err'}`} aria-live="polite">
          {msg.text}
        </span>
      )}

      <ConfirmPopup
        open={confirming}
        title="Unsubscribe?"
        message={
          'Do you want to proceed? Your email will be deleted from the'
          + ' database — no more digest emails. To subscribe again you will'
          + ' need to verify with a new code.'
        }
        confirmLabel="Yes, unsubscribe"
        busy={busy}
        onConfirm={doUnsubscribe}
        onCancel={() => setConfirming(false)}
      />
    </div>
  )
}
