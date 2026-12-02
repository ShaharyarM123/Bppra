import { useEffect, useRef, useState } from 'react'

export const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const POLL_MS = 30000

async function fetchJobs(signal) {
  const response = await fetch(API + '/jobs?limit=500', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('HTTP ' + response.status)
  return (await response.json()).jobs
}

// Start the feed while the jobs page bundle is still loading.
export async function preloadJobs() {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 15000)
  try {
    return { jobs: await fetchJobs(controller.signal) }
  } catch (error) {
    return { error }
  } finally {
    clearTimeout(timeout)
  }
}

export function useJobs(initialRequest) {
  const [jobs, setJobs] = useState([])
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [newIds, setNewIds] = useState(new Set())
  const [refreshing, setRefreshing] = useState(false)
  const [refreshMessage, setRefreshMessage] = useState('')
  const seen = useRef(null)
  const refresh = useRef(null)

  useEffect(() => {
    let disposed = false
    let manualCheck = false
    let request = null
    let first = initialRequest
    const tick = async (manual = false) => {
      if (manual) {
        manualCheck = true
        setRefreshing(true)
        setRefreshMessage('')
      }
      // A click during an automatic check shares its response.
      if (request) return
      const controller = new AbortController()
      request = controller
      const timeout = setTimeout(() => controller.abort(), 15000)
      const options = { signal: controller.signal, cache: 'no-store' }
      try {
        const firstRequest = first
        first = null
        const result = firstRequest ? await firstRequest : null
        if (result?.error) throw result.error
        const incoming = result ? result.jobs : await fetchJobs(controller.signal)
        if (disposed) return
        const previouslyLoaded = seen.current !== null
        const fresh = previouslyLoaded ? incoming.filter((job) => !seen.current.has(job.id)) : []
        setJobs(incoming)
        if (previouslyLoaded) {
          for (const job of incoming) seen.current.add(job.id)
          if (fresh.length) {
            setNewIds((previous) => new Set([...previous, ...fresh.map((job) => job.id)]))
          }
        } else {
          seen.current = new Set(incoming.map((job) => job.id))
        }
        setError(null)
        setLoading(false)

        const statusResponse = await fetch(API + '/status', options).catch(() => null)
        const latestStatus = statusResponse?.ok ? await statusResponse.json().catch(() => null) : null
        if (disposed) return
        setStatus(latestStatus)
        if (manualCheck) {
          const result = !previouslyLoaded ? 'Feed updated' : fresh.length
            ? fresh.length + (fresh.length === 1 ? ' new job' : ' new jobs') : 'No new jobs'
          const time = new Date().toLocaleTimeString()
          setRefreshMessage(result + ' · Checked at ' + time)
          window.dispatchEvent(new Event('hireloom:feed-refreshed'))
        }
      } catch (problem) {
        if (!disposed) {
          setError(problem.message || 'API unreachable')
          if (manualCheck) setRefreshMessage('Could not refresh the feed. Please try again.')
        }
      } finally {
        clearTimeout(timeout)
        if (!disposed) {
          setLoading(false)
          setRefreshing(false)
        }
        manualCheck = false
        request = null
      }
    }

    refresh.current = () => tick(true)
    tick()
    const checkVisible = () => { if (!document.hidden) tick() }
    const timer = setInterval(checkVisible, POLL_MS)
    document.addEventListener('visibilitychange', checkVisible)
    return () => {
      disposed = true
      refresh.current = null
      clearInterval(timer)
      document.removeEventListener('visibilitychange', checkVisible)
      request?.abort()
    }
  }, [initialRequest])

  return { jobs, status, error, loading, newIds, refreshing, refreshMessage, refresh: () => refresh.current?.() }
}
