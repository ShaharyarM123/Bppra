import { useCallback, useEffect, useState } from 'react'
import { API } from './useJobs'

const CHANGED = 'hireloom:alerts-changed'

async function request(path, options) {
  const response = await fetch(API + path, { cache: 'no-store', ...options })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'HTTP ' + response.status)
  return data
}

// Server-side keyword alert rules — agent ko matching nayi job/notice mili
// to seedha Gmail email. Jobs aur Notices ke rules alag-alag hote hain.
export function useAlerts(kind) {
  const [rules, setRules] = useState([])
  const [log, setLog] = useState([])
  const [meta, setMeta] = useState({ email_configured: false, email_to: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const data = await request('/alerts' + (kind ? `?kind=${kind}` : ''))
      setRules(Array.isArray(data.rules) ? data.rules : [])
      setLog(Array.isArray(data.log) ? data.log : [])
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
      return await request('/alerts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...payload, kind }),
      })
    } finally {
      setBusy(false)
      window.dispatchEvent(new Event(CHANGED))
    }
  }, [kind])

  const remove = useCallback(async (id) => {
    setBusy(true)
    try {
      return await request('/alerts/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id }),
      })
    } finally {
      setBusy(false)
      window.dispatchEvent(new Event(CHANGED))
    }
  }, [])

  return { rules, log, meta, error, loading, busy, create, remove, reload: load }
}
