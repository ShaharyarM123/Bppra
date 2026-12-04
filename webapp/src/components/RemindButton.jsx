import { useEffect, useRef, useState } from 'react'

const POP_WIDTH = 276

const pad = (n) => String(n).padStart(2, '0')
const localInput = (d) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`

const fmtWhen = (iso) => {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 16)
  return d.toLocaleString(undefined, {
    day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
  })
}

// Ek card par ⏰ — quick times ya custom time par reminder (email) set karta hai.
export default function RemindButton({ kind, item, hasPending, busy, onCreate }) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState(null)
  const [custom, setCustom] = useState('')
  const [note, setNote] = useState('')
  const [result, setResult] = useState(null) // { ok, text }
  const wrap = useRef(null)
  const trigger = useRef(null)

  // Doosra popover khule to ye band ho jaye.
  useEffect(() => {
    const close = () => setOpen(false)
    window.addEventListener('hireloom:remind-close', close)
    return () => window.removeEventListener('hireloom:remind-close', close)
  }, [])

  // Bahar click ya Escape se band.
  useEffect(() => {
    if (!open) return
    const onDown = (event) => {
      if (wrap.current?.contains(event.target) || trigger.current?.contains(event.target)) return
      setOpen(false)
    }
    const onKey = (event) => { if (event.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const show = (event) => {
    event.preventDefault()
    event.stopPropagation()
    window.dispatchEvent(new Event('hireloom:remind-close'))
    const rect = event.currentTarget.getBoundingClientRect()
    const left = Math.max(10, Math.min(rect.right - POP_WIDTH, window.innerWidth - POP_WIDTH - 10))
    // Jis taraf zyada jagah ho usi taraf khulega; maxHeight available space mutabiq.
    const spaceBelow = window.innerHeight - rect.bottom
    const spaceAbove = rect.top
    const clamp = (space) => Math.max(160, Math.min(430, space - 16))
    const style = spaceBelow >= 320 || spaceBelow >= spaceAbove
      ? { left, top: rect.bottom + 8, maxHeight: clamp(spaceBelow) }
      : { left, bottom: Math.max(8, window.innerHeight - rect.top + 8), maxHeight: clamp(spaceAbove) }
    setPos(style)
    setResult(null)
    setOpen((was) => !was)
  }

  const quick = () => {
    const now = new Date()
    const tomorrow9 = new Date(now)
    tomorrow9.setDate(now.getDate() + 1)
    tomorrow9.setHours(9, 0, 0, 0)
    return [
      { key: 'now', label: '📧 Abhi bhejo', sendNow: true },
      { key: '1h', label: '⏰ 1 ghanta', at: new Date(now.getTime() + 3600e3) },
      { key: '3h', label: '⏰ 3 ghante', at: new Date(now.getTime() + 3 * 3600e3) },
      { key: 'tmr', label: '🌅 Kal 9 AM', at: tomorrow9 },
      { key: '3d', label: '📅 3 din baad', at: new Date(now.getTime() + 3 * 86400e3) },
      { key: '7d', label: '🗓 1 hafte baad', at: new Date(now.getTime() + 7 * 86400e3) },
    ]
  }

  const submit = async (payload) => {
    setResult(null)
    try {
      const data = await onCreate({
        kind,
        item_id: String(item.id),
        title: item.title || 'Untitled',
        url: item.url || '',
        note,
        ...payload,
      })
      if (data.delivery) {
        const via = data.delivery.channel === 'email' ? 'Email bheja ✅' : 'Desktop popup bhej di ✅'
        setResult({ ok: true, text: `${via} — ${item.title || ''}`.slice(0, 140) })
        setNote('')
      } else {
        setResult({ ok: true, text: `Reminder set: ${fmtWhen(data.reminder.remind_at)} — Reminders tab me dekhein.` })
        setNote('')
      }
    } catch (error) {
      setResult({ ok: false, text: error.message || 'Reminder set nahi ho saka' })
    }
  }

  const pick = (option) => submit(
    option.sendNow ? { send_now: true } : { remind_at: option.at.toISOString() }
  )

  const submitCustom = () => {
    if (!custom) { setResult({ ok: false, text: 'Pehle time chunein' }); return }
    const when = new Date(custom)
    if (Number.isNaN(when.getTime())) { setResult({ ok: false, text: 'Time galat hai' }); return }
    submit({ remind_at: when.toISOString() })
  }

  return (
    <>
      <button
        ref={trigger}
        type="button"
        className={`remind-btn${hasPending ? ' on' : ''}`}
        aria-pressed={!!hasPending}
        aria-label={hasPending ? 'Reminder already set for this item' : 'Remind me later'}
        title={hasPending ? 'Reminder set — click to manage' : 'Remind me later (email)'}
        onClick={show}
      >
        ⏰
      </button>

      {open && pos && (
        <div
          ref={wrap}
          className="remind-pop"
          style={pos}
          role="dialog"
          aria-label={`Remind me later — ${item.title || ''}`}
        >
          <h4>⏰ Remind me later</h4>
          <span className="remind-pop-title">{item.title}</span>

          <div className="remind-quick">
            {quick().map((option) => (
              <button
                key={option.key}
                type="button"
                disabled={busy}
                onClick={() => pick(option)}
              >
                {option.label}
              </button>
            ))}
          </div>

          <div className="remind-custom">
            <input
              type="datetime-local"
              value={custom}
              onChange={(e) => setCustom(e.target.value)}
              aria-label="Custom reminder time"
            />
            <button type="button" className="remind-set" disabled={busy} onClick={submitCustom}>
              Set
            </button>
          </div>

          <input
            className="remind-note"
            type="text"
            placeholder="Note (optional) — kya yaad rakhna hai"
            value={note}
            maxLength={300}
            onChange={(e) => setNote(e.target.value)}
            aria-label="Reminder note"
          />

          <p className={`remind-result${result ? (result.ok ? ' ok' : ' err') : ''}`} aria-live="polite">
            {busy && !result
              ? 'Bhej raha hoon…'
              : result?.text || 'Email par yaad aayega (SMTP set na ho to desktop popup).'}
          </p>
        </div>
      )}
    </>
  )
}
