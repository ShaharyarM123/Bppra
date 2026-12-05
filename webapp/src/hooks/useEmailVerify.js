import { useCallback, useState } from 'react'
import { API } from './useJobs'

const KEY = 'hireloom.verifiedEmail'

async function post(path, body) {
  const response = await fetch(API + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || 'HTTP ' + response.status)
  return data
}

// Email verification — 1-minute 6-digit code. Rule/subscription banane se
// pehle email verify hota hai; token localStorage me save rehta hai taake
// user ko har baar code na dalna pare. Unsubscribe/delete par token hat
// jata hai -> dobara verify karna parta hai.
export function useEmailVerify() {
  const [verified, setVerified] = useState(() => {
    try {
      const raw = localStorage.getItem(KEY)
      const record = raw ? JSON.parse(raw) : null
      return record && record.email && record.token ? record : null
    } catch {
      return null
    }
  })
  const [sending, setSending] = useState(false)
  const [checking, setChecking] = useState(false)

  const sendCode = useCallback(async (email) => {
    setSending(true)
    try {
      return await post('/alerts/verify/send', { email })
    } finally {
      setSending(false)
    }
  }, [])

  const checkCode = useCallback(async (email, code) => {
    setChecking(true)
    try {
      const data = await post('/alerts/verify/check', { email, code })
      const record = { email: String(email).trim().toLowerCase(), token: data.token }
      try {
        localStorage.setItem(KEY, JSON.stringify(record))
      } catch {
        // storage blocked — session ke liye state phir bhi kaam karegi
      }
      setVerified(record)
      return record
    } finally {
      setChecking(false)
    }
  }, [])

  const forget = useCallback(() => {
    try {
      localStorage.removeItem(KEY)
    } catch {
      // ignore
    }
    setVerified(null)
  }, [])

  // Is email ka valid token hai? (email change ho to purana token kaam nahi)
  const tokenFor = useCallback((email) => {
    const value = String(email || '').trim().toLowerCase()
    return verified && verified.email === value ? verified.token : null
  }, [verified])

  return { verified, sending, checking, sendCode, checkCode, forget, tokenFor }
}
