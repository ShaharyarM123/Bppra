import { useCallback, useEffect, useState } from 'react'
import { API } from './useJobs'

const CHANGED = 'hireloom:reminders-changed'

async function request(path, options) {
  const response = await fetch(API + path, { cache: 'no-store', ...options })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'HTTP ' + response.status)
  return data
}

// Server-side reminders (Gmail email, warna desktop popup) — jobs aur notices.
export function useReminders(kind) {
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({ email_configured: false, email_to: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const data = await request('/reminders' + (kind ? `?kind=${kind}` : ''))
      setItems(Array.isArray(data.reminders) ? data.reminders : [])
      setMeta({
        email_configured: !!data.email_configured,
        email_to: data.email_to || '',
      })
      setError('')
    } catch (problem) {
      setError(problem.message || 'API unreachable')
    } finally {
      setLoading(false)
    }
  }, [kind])

  useEffect(() => {
    load()
    const onChange = () => load()
    window.addEventListener(CHANGED, onChange)
    const timer = setInterval(() => { if (!document.hidden) load() }, 30000)
    return () => {
      window.removeEventListener(CHANGED, onChange)
      clearInterval(timer)
    }
  }, [load])

  const create = useCallback(async (payload) => {
    setBusy(true)
    try {
      return await request('/reminders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
    } finally {
      setBusy(false)
      window.dispatchEvent(new Event(CHANGED))
    }
  }, [])

  const cancel = useCallback(async (id) => {
    const data = await request('/reminders/cancel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    })
    window.dispatchEvent(new Event(CHANGED))
    return data.ok
  }, [])

  return { items, meta, error, loading, busy, create, cancel, reload: load }
}
