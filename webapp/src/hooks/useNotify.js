import { useEffect, useRef, useState } from 'react'
import { API } from './useJobs'

const SUPPORTED = window.isSecureContext && 'serviceWorker' in navigator &&
  'PushManager' in window && 'Notification' in window
const DISMISSED = 'hireloom-notif-prompt'

function decodeKey(key) {
  const value = key.replace(/-/g, '+').replace(/_/g, '/')
  return Uint8Array.from(atob(value.padEnd(Math.ceil(value.length / 4) * 4, '=')), (c) => c.charCodeAt(0))
}

function matchingKey(subscription, key) {
  const current = subscription.options.applicationServerKey
  return !!current && current.byteLength === key.length &&
    new Uint8Array(current).every((byte, index) => byte === key[index])
}

async function updateSubscription(action, subscription) {
  const response = await fetch(API + '/push/' + action, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subscription }),
  })
  if (!response.ok) throw new Error('Could not update job alerts. Please try again.')
}

export function useNotify() {
  const [available, setAvailable] = useState(false)
  const [subscribed, setSubscribed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [showPrompt, setShowPrompt] = useState(false)
  const [error, setError] = useState('')
  const worker = useRef(null)

  useEffect(() => {
    if (!SUPPORTED) return
    let disposed = false
    let timer
    async function setup() {
      const response = await fetch(API + '/push/config')
      if (!response.ok) return
      const { enabled, publicKey } = await response.json()
      if (disposed || !enabled) return
      const key = decodeKey(publicKey)
      await navigator.serviceWorker.register('/hireloom-sw.js')
      const registration = await navigator.serviceWorker.ready
      if (disposed) return
      const subscription = await registration.pushManager.getSubscription()
      if (disposed) return
      worker.current = { registration, key, subscription }
      setAvailable(true)
      if (subscription && Notification.permission === 'granted' && matchingKey(subscription, key)) {
        await updateSubscription('subscribe', subscription)
        if (!disposed) setSubscribed(true)
      } else if (Notification.permission === 'default') {
        let dismissed = false
        try {
          dismissed = Boolean(localStorage.getItem(DISMISSED))
        } catch {}
        // Touch users can opt in from the feed without interrupting scrolling.
        if (!dismissed && !window.matchMedia('(pointer: coarse), (max-width: 768px)').matches) timer = window.setTimeout(() => setShowPrompt(true), 3000)
      }
    }
    setup().catch(() => {
      if (!disposed) setError('Job alerts are temporarily unavailable.')
    })
    return () => {
      disposed = true
      window.clearTimeout(timer)
    }
  }, [])

  const dismiss = () => {
    try {
      localStorage.setItem(DISMISSED, '1')
    } catch {}
    setShowPrompt(false)
  }

  const allow = async () => {
    if (!worker.current || busy) return
    dismiss()
    setBusy(true)
    setError('')
    try {
      const state = worker.current
      const { registration, key } = state
      if (state.subscription && !matchingKey(state.subscription, key)) {
        await updateSubscription('unsubscribe', state.subscription)
        await state.subscription.unsubscribe()
        state.subscription = null
      }
      // On the normal opt-in path, subscribe directly from the user's click.
      if (!state.subscription) {
        state.subscription = await registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: key,
        })
      }
      await updateSubscription('subscribe', state.subscription)
      setSubscribed(true)
    } catch {
      setError(Notification.permission === 'denied'
        ? 'Allow notifications in your browser settings to enable job alerts.'
        : 'Could not enable job alerts. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  const disable = async () => {
    if (!worker.current || busy) return
    setBusy(true)
    setError('')
    try {
      const { subscription } = worker.current
      if (subscription) {
        await updateSubscription('unsubscribe', subscription)
        await subscription.unsubscribe()
        worker.current.subscription = null
      }
      setSubscribed(false)
    } catch {
      setError('Could not turn off job alerts. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return { available, subscribed, busy, error, showPrompt, allow, disable, dismiss }
}
