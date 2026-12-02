import { useEffect, useRef, useState, useCallback } from 'react'

export const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

export function useLiveScraper() {
  const [isRunning, setIsRunning] = useState(false)
  const [stats, setStats] = useState({
    total_in_db: 0,
    session_scraped: 0,
    new_saved: 0,
    started_at: null,
    finished_at: null,
  })
  const [sources, setSources] = useState({})
  const [logs, setLogs] = useState([])
  const [jobs, setJobs] = useState([])
  const [error, setError] = useState(null)
  const esRef = useRef(null)

  // Poll fallback
  const fetchStatus = useCallback(async () => {
    try {
      const res = await fetch(`${API}/scrape/status`)
      if (!res.ok) throw new Error('HTTP ' + res.status)
      const data = await res.json()
      setIsRunning(Boolean(data.stats?.is_running))
      if (data.stats) setStats(data.stats)
      if (data.sources) setSources(data.sources)
      if (data.logs) setLogs(data.logs)
      if (data.jobs) setJobs(data.jobs)
    } catch (err) {
      setError(err.message)
    }
  }, [])

  useEffect(() => {
    fetchStatus()

    let active = true
    let eventSource = null

    try {
      eventSource = new EventSource(`${API}/scrape/stream`)
      esRef.current = eventSource

      eventSource.addEventListener('init', (e) => {
        if (!active) return
        try {
          const data = JSON.parse(e.data)
          setIsRunning(Boolean(data.stats?.is_running))
          if (data.stats) setStats(data.stats)
          if (data.sources) setSources(data.sources)
          if (data.logs) setLogs(data.logs)
          if (data.jobs) setJobs(data.jobs)
        } catch {}
      })

      eventSource.addEventListener('start', (e) => {
        if (!active) return
        setIsRunning(true)
        setJobs([])
      })

      eventSource.addEventListener('log', (e) => {
        if (!active) return
        try {
          const item = JSON.parse(e.data)
          setLogs((prev) => [...prev.slice(-250), item])
        } catch {}
      })

      eventSource.addEventListener('source_update', (e) => {
        if (!active) return
        try {
          const { source, data } = JSON.parse(e.data)
          setSources((prev) => ({ ...prev, [source]: data }))
        } catch {}
      })

      eventSource.addEventListener('job_found', (e) => {
        if (!active) return
        try {
          const job = JSON.parse(e.data)
          setJobs((prev) => [job, ...prev])
          setStats((prev) => ({
            ...prev,
            session_scraped: prev.session_scraped + 1,
            new_saved: job.is_new ? prev.new_saved + 1 : prev.new_saved,
            total_in_db: job.is_new ? prev.total_in_db + 1 : prev.total_in_db,
          }))
        } catch {}
      })

      eventSource.addEventListener('complete', (e) => {
        if (!active) return
        try {
          const summary = JSON.parse(e.data)
          setIsRunning(false)
          setStats(summary)
        } catch {}
      })

      eventSource.onerror = () => {
        // Fallback to polling every 3 seconds if SSE drops
        fetchStatus()
      }
    } catch {
      // In case EventSource fails
      const interval = setInterval(fetchStatus, 3000)
      return () => clearInterval(interval)
    }

    return () => {
      active = false
      if (eventSource) eventSource.close()
    }
  }, [fetchStatus])

  const startScraping = async () => {
    setError(null)
    try {
      const res = await fetch(`${API}/scrape/start`, { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.message || 'Failed to start')
      setIsRunning(true)
      return data
    } catch (err) {
      setError(err.message)
      throw err
    }
  }

  return {
    isRunning,
    stats,
    sources,
    logs,
    jobs,
    error,
    startScraping,
    refreshStatus: fetchStatus,
  }
}
