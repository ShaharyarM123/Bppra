import { useEffect, useRef, useState } from 'react'
import { API } from './useJobs'

const POLL_MS = 60000

async function requestNotices(signal) {
  const response = await fetch(API + '/notices?limit=500', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('HTTP ' + response.status)
  const data = await response.json()
  return {
    posts: data.posts || [],
    generatedAt: data.generated_at || null,
    total: data.total ?? data.count ?? (data.posts || []).length,
    sectionsOk: data.sections_ok || [],
    sectionsFailed: data.sections_failed || [],
    cached: Boolean(data.cached),
  }
}

async function refreshNotices() {
  // Ask the local agent to re-scrape the four listing pages, then read the cache.
  try {
    const response = await fetch(API + '/notices/refresh', { method: 'POST' })
    if (!response.ok) throw new Error('HTTP ' + response.status)
  } catch (error) {
    // A stale-but-valid cache is still more useful than an empty page.
    return { warning: 'Refresh failed — showing last saved list.' }
  }
  return {}
}

export function useNotices() {
  const [posts, setPosts] = useState([])
  const [meta, setMeta] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [refreshMessage, setRefreshMessage] = useState('')
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    const controller = new AbortController()

    async function load() {
      try {
        const data = await requestNotices(controller.signal)
        if (!mounted.current) return
        setPosts(data.posts)
        setMeta(data)
        setError(null)
      } catch (err) {
        if (err.name === 'AbortError' || !mounted.current) return
        setError(err)
      } finally {
        if (mounted.current) setLoading(false)
      }
    }

    load()
    const timer = setInterval(load, POLL_MS)
    return () => {
      mounted.current = false
      controller.abort()
      clearInterval(timer)
    }
  }, [])

  async function refresh() {
    if (refreshing) return
    setRefreshing(true)
    setRefreshMessage('')
    const result = await refreshNotices()
    try {
      const data = await requestNotices()
      if (!mounted.current) return
      setPosts(data.posts)
      setMeta(data)
      setError(null)
      setRefreshMessage(result.warning || `Updated · ${data.total} notices`)
    } catch (err) {
      if (mounted.current) setError(err)
    } finally {
      if (mounted.current) setRefreshing(false)
    }
  }

  return { posts, meta, error, loading, refreshing, refreshMessage, refresh }
}
